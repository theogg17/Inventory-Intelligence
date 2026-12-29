"""Recuperación de ventas ocultas en FreshRetailNet-50K."""
import argparse
import hashlib
import json
import shutil
import tempfile
import urllib.request
from pathlib import Path

import numpy as np
import pyarrow.compute as pc
import pyarrow.parquet as pq

VERSION = "c374e85975c82816c495acfa904cc55ab14a47d3"
HUELLAS = {
    "train": "6706832db892bbae4969c19d87e07975d2543d2ba7d7d4756360654785de5a3d",
    "eval": "1b118840664280c6b88bffc84c80ee1f54c05d911e354b7599e5da10995e960e",
}
CORTES = (12, 16, 19)
COLUMNAS = ["store_id", "product_id", "dt", "hours_sale", "hours_stock_status",
            "stock_hour6_22_cnt"]


def verificar(ruta, nombre):
    with ruta.open("rb") as archivo:
        if hashlib.file_digest(archivo, "sha256").hexdigest() != HUELLAS[nombre]:
            raise ValueError(f"SHA-256 incorrecto para {ruta}")


def obtener(nombre, descargar):
    ruta = Path("datos") / f"{nombre}.parquet"
    if descargar and not ruta.exists():
        ruta.parent.mkdir(exist_ok=True)
        url = f"https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K/resolve/{VERSION}/data/{ruta.name}"
        with tempfile.TemporaryDirectory(dir=ruta.parent) as carpeta:
            temporal = Path(carpeta) / ruta.name
            with urllib.request.urlopen(url, timeout=120) as origen, temporal.open("wb") as salida:
                shutil.copyfileobj(origen, salida)
            verificar(temporal, nombre)
            temporal.replace(ruta)
    verificar(ruta, nombre)
    return ruta


def exigir(condicion, mensaje):
    if not condicion:
        raise ValueError(mensaje)


def bloques(ruta, inicio, dias):
    fechas = np.datetime64(inicio) + np.arange(dias)
    for b in pq.ParquetFile(ruta).iter_batches(500 * dias, columns=COLUMNAS):
        exigir(all(c.null_count == 0 for c in b.columns), "Hay datos nulos")
        claves = []
        for campo in ("store_id", "product_id"):
            matriz = b[campo].to_numpy().reshape(-1, dias)
            exigir(np.all(matriz == matriz[:, :1]), "Serie desordenada")
            claves.append(matriz[:, 0])
        calendario = pc.cast(b["dt"], "date32").to_numpy(zero_copy_only=False)
        exigir(np.all(calendario.reshape(-1, dias) == fechas), "Calendario incorrecto")

        def horas(campo):
            lista = b[campo]
            exigir(pc.all(pc.equal(pc.list_value_length(lista), 24)).as_py(), "Faltan horas")
            return pc.list_flatten(lista).to_numpy().reshape(-1, dias, 24)[:, :, 6:22]

        ventas = horas("hours_sale")
        estado = horas("hours_stock_status")
        exigir(np.isfinite(ventas).all() and (ventas >= 0).all(), "Ventas inválidas")
        exigir(((estado == 0) | (estado == 1)).all(), "Estado no binario")
        faltan = estado.sum(axis=2)
        exigir(np.array_equal(faltan.ravel(), b["stock_hour6_22_cnt"].to_numpy()),
               "Las horas sin stock no coinciden con el indicador diario")
        yield list(zip(*claves)), ventas, faltan


def estimar(previas, completas, observado, corte):
    """Devuelve ventas adicionales estimadas sin recibir el tramo oculto del día actual."""
    antes = previas[:, :, :corte-6].sum(axis=2)
    resto = previas[:, :, corte-6:].sum(axis=2)
    n = completas.sum(axis=1, keepdims=True)
    suma = (resto * completas).sum(axis=1, keepdims=True)
    base = (antes * completas).sum(axis=1, keepdims=True)
    media = suma / np.maximum(n, 1)
    orden = np.sort(np.where(completas, resto, np.inf), axis=1)
    mediana = np.where(n > 0, np.take_along_axis(orden, np.maximum(0, (n-1)//2), 1), 0)
    perfil = np.where(base > 0, observado * suma / np.where(base > 0, base, 1), media)
    return {"Sin ajuste": np.zeros_like(observado), "Media": media,
            "Mediana": mediana, "Perfil proporcional": perfil}


def ejecutar(train, prueba):
    acumulados, resumen, series = {}, {}, set()
    pares = zip(bloques(train, "2024-03-28", 90), bloques(prueba, "2024-06-26", 7), strict=True)
    for (claves, x, s), (otras, y, t) in pares:
        exigir(claves == otras, "Los productos no están alineados")
        series.update(claves)
        for nombre, estado in (("train", s), ("eval", t)):
            cuenta = resumen.setdefault(nombre, np.zeros(3, dtype=np.int64))
            cuenta += [estado.size, np.count_nonzero(estado), estado.sum()]
        for etapa, hist, stock, actual, valido in (
            ("validacion", x[:, :76], s[:, :76], x[:, 76:], s[:, 76:] == 0),
            ("prueba", x, s, y, t == 0),
        ):
            for h in CORTES:
                visto = actual[:, :, :h-6].sum(axis=2)
                oculto = actual[:, :, h-6:].sum(axis=2)
                for metodo, pred in estimar(hist, stock == 0, visto, h).items():
                    error = (pred - oculto)[valido]
                    total = acumulados.setdefault((etapa, h, metodo), np.zeros(4))
                    total += [error.size, np.abs(error).sum(), error.sum(), oculto[valido].sum()]
    exigir(len(series) == 50000 and resumen["train"][0] == 4500000, "Panel incompleto")
    salida = {"version": VERSION, "series": len(series)}
    for nombre, (n, afectados, horas) in resumen.items():
        salida[nombre] = dict(filas=int(n), con_quiebre=int(afectados),
                              porcentaje_horas_sin_stock=round(100 * horas / (16*n), 4))
    for h in CORTES:
        resultado = salida[str(h)] = {}
        for etapa in ("validacion", "prueba"):
            tabla = resultado[etapa] = {}
            for (e, corte, metodo), (n, absoluto, sesgo, ocultas) in acumulados.items():
                if (e, corte) == (etapa, h):
                    tabla[metodo] = dict(n=int(n), mae=round(absoluto/n, 8),
                                         sesgo=round(sesgo/n, 8),
                                         error_relativo_agregado_pct=round(100*absoluto/ocultas, 4))
            if etapa == "validacion":
                resultado["elegido"] = min(tabla, key=lambda m: acumulados[etapa, h, m][1])
    return salida


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--descargar", action="store_true", help="Descargar archivos ausentes")
    opciones = parser.parse_args()
    informe = ejecutar(*(obtener(n, opciones.descargar) for n in ("train", "eval")))
    print(json.dumps(informe, ensure_ascii=False, indent=2))
