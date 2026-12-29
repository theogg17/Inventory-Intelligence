"""Políticas de inventario de un período. Ver docs/protocolo_m11.md."""
import argparse
import json
from pathlib import Path

import numpy as np

from estudios.m9 import FECHA, VERSION, intervalo
from estudios.pronosticos_m11 import PRIMERO

COSTOS = (0.5, 1, 2, 4)
CONTRASTES = (("A+", "B"), ("A", "B"), ("B", "O"), ("A+", "A"), ("A", "O"))


def pedidos(pred, ventas, completos, inicio, ventana=14, grupos=10):
    """Devuelve un pedido por costo, serie y día. No recibe datos futuros de calibración."""
    pasado = slice(inicio-ventana, inicio)
    ok = completos[:, pasado]
    p = pred[:, pasado][ok]
    if not p.size:
        raise ValueError("La ventana no tiene jornadas completas")
    residuos = ventas[:, pasado][ok] - p
    bordes = np.quantile(p, np.arange(1, grupos)/grupos)
    etiquetas = np.searchsorted(bordes, p, side="right")
    puntos = np.array(COSTOS)/(1+np.array(COSTOS))
    ajustes = np.empty((len(COSTOS), grupos))
    for g in range(grupos):
        r = residuos[etiquetas == g]
        ajustes[:, g] = np.quantile(r if len(r) >= 30 else residuos, puntos,
                                    method="inverted_cdf")
    semana = pred[:, inicio:inicio+7]
    grupo = np.searchsorted(bordes, semana, side="right")
    return np.maximum(0, semana + ajustes[:, grupo])


def perdida(venta, pedido, k):
    return k*np.maximum(venta-pedido, 0) + np.maximum(pedido-venta, 0)


def limites(ventas, ok, primero, segundo, k):
    # La diferencia es monótona entre ambos pedidos y constante fuera de ellos.
    observado = perdida(ventas, primero, k) - perdida(ventas, segundo, k)
    extremo = np.where(ok, observado, k*(segundo-primero))
    return np.array([np.minimum(observado, extremo).mean(),
                     np.maximum(observado, extremo).mean()])


def dias(ventas, ok, pedido, k):
    error = pedido-ventas
    return np.column_stack([ok.sum(0), (perdida(ventas, pedido, k)*ok).sum(0),
                            (np.maximum(-error, 0)*ok).sum(0),
                            (np.maximum(error, 0)*ok).sum(0),
                            ((error >= 0) & ok).sum(0)])


def metricas(tabla):
    n, costo, falta, sobra, cubiertos = tabla.sum(0)
    return dict(perdida=costo/n, falta=falta/n, sobra=sobra/n, cobertura=cubiertos/n)


def comparar(tablas, cotas):
    medidas = {clave: metricas(t) for clave, t in tablas.items()}
    diferencias = {}
    for a, b in CONTRASTES:
        delta = medidas[a]["perdida"]-medidas[b]["perdida"]
        diferencias[f"{a} menos {b}"] = dict(
            delta=delta, limites_panel=np.mean(cotas[a, b], axis=0).tolist(),
            ic95={str(l): intervalo(tablas[b], tablas[a], l) for l in (3, 7, 14)})
    semanas = []
    for i in range(0, 42, 7):
        semanas.append(dict(desde=str(FECHA+55+i), n=int(tablas["O"][i:i+7, 0].sum()),
                            perdida={m: metricas(t[i:i+7])["perdida"] for m, t in tablas.items()}))
    return dict(medidas=medidas, contrastes=diferencias, semanas=semanas)


def evaluar(v, ok, o, a, ventana=14, grupos=10):
    if v.ndim != 2 or v.shape[1] != 56 or any(x.shape != v.shape for x in (ok, o, a)):
        raise ValueError("Se requieren ocho semanas alineadas")
    if ok.dtype != bool or not ok.any(axis=0).all():
        raise ValueError("Máscara inválida o fecha sin evaluables")
    if any(not np.isfinite(x).all() or (x < 0).any() for x in (v, o, a)):
        raise ValueError("Ventas o predicciones inválidas")
    tablas = {k: {m: [] for m in ("O", "A", "B", "A+")} for k in COSTOS}
    cotas = {k: {par: [] for par in CONTRASTES} for k in COSTOS}
    for inicio in range(14, 56, 7):
        s = slice(inicio, inicio+7)
        b = pedidos(o, v, ok, inicio, ventana, grupos)
        plus = pedidos(a, v, ok, inicio, ventana, grupos)
        for j, k in enumerate(COSTOS):
            q = {"O": o[:, s], "A": a[:, s], "B": b[j], "A+": plus[j]}
            for m in q:
                tablas[k][m].append(dias(v[:, s], ok[:, s], q[m], k))
            for u, w in CONTRASTES:
                cotas[k][u, w].append(limites(v[:, s], ok[:, s], q[u], q[w], k))
    return {str(k): comparar({m: np.vstack(t) for m, t in tablas[k].items()}, cotas[k])
            for k in COSTOS}


def analizar(ruta):
    with np.load(ruta) as datos:
        if str(datos["version"]) != VERSION:
            raise ValueError("Versión de FreshRetailNet inesperada")
        v, ok, o, a = (datos[k] for k in ("ventas", "completos", "original", "reconstruido"))
    principal = evaluar(v, ok, o, a)
    sensibilidad = {}
    for nombre, ventana, grupos in (("7_dias", 7, 10), ("global", 14, 1)):
        variante = evaluar(v, ok, o, a, ventana, grupos)
        sensibilidad[nombre] = {k: dict(perdidas={m: r["perdida"] for m, r in t["medidas"].items()},
                                         delta=t["contrastes"]["A+ menos B"]["delta"],
                                         ic95=t["contrastes"]["A+ menos B"]["ic95"]["7"])
                                for k, t in variante.items()}
    return dict(datos=VERSION, series=len(v), n=int(ok[:, 14:].sum()), total=ok[:, 14:].size,
                principal=principal, sensibilidad=sensibilidad)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("ruta", type=Path)
    informe = analizar(p.parse_args().ruta)
    print(json.dumps(informe, indent=2, ensure_ascii=False, allow_nan=False))
