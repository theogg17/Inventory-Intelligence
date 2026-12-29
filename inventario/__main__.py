"""Interfaz de consola para un producto y una sucursal."""

import argparse
import csv
from datetime import date, timedelta
from pathlib import Path
from statistics import mean

from .motor import MODELOS, Costos, evaluar


def leer(ruta):
    dias, unidades = [], []
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        lector = csv.DictReader(archivo)
        if lector.fieldnames != ["fecha", "demanda"]:
            raise ValueError("Se esperan las columnas fecha,demanda en ese orden.")
        for fila in lector:
            if None in fila or not fila["fecha"] or not fila["demanda"]:
                raise ValueError(f"Fila incompleta o con columnas extra en línea {lector.line_num}.")
            dia = date.fromisoformat(fila["fecha"])
            if dias and (dia - dias[-1]).days != 1:
                raise ValueError(f"Fecha duplicada, desordenada o faltante cerca de {dia}.")
            dias.append(dia)
            unidades.append(int(fila["demanda"]))
    return dias, unidades


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archivo", type=Path, nargs="?", default=Path("ejemplos/panaderia.csv"))
    parser.add_argument("--falta", type=float, default=40, help="UYU por unidad faltante")
    parser.add_argument("--sobra", type=float, default=10, help="UYU por unidad sobrante")
    parser.add_argument("--detalle", type=Path, help="Nuevo CSV de resultados diarios")
    args = parser.parse_args()
    try:
        dias, serie = leer(args.archivo)
        costos = Costos(args.falta, args.sobra)
        ganador, filas = evaluar(serie, costos)
        for f in filas:
            f["fecha"] = dias[0] + timedelta(days=f.pop("indice"))
            f["elegido"] = f["modelo"] == ganador
        if args.detalle:
            with args.detalle.open("x", encoding="utf-8", newline="") as archivo:
                escritor = csv.DictWriter(archivo, fieldnames=list(filas[0]))
                escritor.writeheader()
                escritor.writerows(filas)
    except (ValueError, OSError) as error:
        parser.error(str(error))

    print(f"{args.archivo} | Costo supuesto en UYU por falta {costos.falta:g}, por sobra {costos.sobra:g}")
    for etapa in ("validación", "prueba"):
        datos = [f for f in filas if f["etapa"] == etapa]
        print(f"\n{etapa.upper()} · {datos[0]['fecha']} al {datos[-1]['fecha']}")
        print(f"{'Modelo':26} {'MAE':>7} {'Faltan':>8} {'Sobran':>8} {'Costo UYU':>12}")
        for modelo in MODELOS:
            grupo = [f for f in datos if f["modelo"] == modelo]
            print(f"{modelo:26} {mean(f['error_absoluto'] for f in grupo):7.2f}"
                  f" {sum(f['faltantes'] for f in grupo):8} {sum(f['sobrantes'] for f in grupo):8}"
                  f" {sum(f['costo'] for f in grupo):12.2f}")
    manana = next(f for f in filas if f["etapa"] == "mañana" and f["elegido"])
    print(f"\nElegido en validación · {ganador}")
    print(f"Para el {manana['fecha']} se pronostican {manana['pronostico']:.2f} unidades."
          f" Producción sugerida · {manana['pedido']} unidades.")


if __name__ == "__main__":
    main()
