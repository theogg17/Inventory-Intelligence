"""Ocho semanas de pronósticos fuera de muestra con las especificaciones de M9."""
import argparse
from pathlib import Path

import numpy as np

from estudios.m8 import MODELOS, VERSION, muestra, preparar
from estudios.m9 import FECHA, TRATOS

PRIMERO = 41


def predecir(ventas, completos, trato):
    x, y, dias = preparar(ventas, completos, trato)
    x = x.astype("float32")
    semanas = []
    for inicio in range(PRIMERO, 97, 7):
        anteriores = dias < inicio
        semana = (dias >= inicio) & (dias < inicio+7)
        modelo = MODELOS["LightGBM"]().set_params(n_jobs=4)
        modelo.fit(x[anteriores], y[anteriores])
        pred = np.maximum(0, modelo.predict(x[semana]))
        semanas.append(pred.reshape(len(ventas), 7))
        print(trato, FECHA+inicio, flush=True)
    return np.hstack(semanas)


def generar(ruta, por_bloque):
    ruta.parent.mkdir(exist_ok=True, parents=True)
    if ruta.exists():
        raise FileExistsError(ruta)
    ventas, completos = muestra(por_bloque)
    original, reconstruido = [predecir(ventas, completos, t) for t in TRATOS]
    with ruta.open("xb") as salida:
        np.savez_compressed(salida, version=VERSION, ventas=ventas[:, PRIMERO:],
                            completos=completos[:, PRIMERO:], original=original,
                            reconstruido=reconstruido)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("ruta", type=Path)
    p.add_argument("--por-bloque", type=int, choices=[10, 50, 100, 500], default=10)
    args = p.parse_args()
    generar(args.ruta, args.por_bloque)
