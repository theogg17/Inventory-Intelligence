"""Comparación pareada por fecha para LightGBM con y sin reconstrucción."""
import argparse
import json
from pathlib import Path

import numpy as np

from estudios.m8 import MODELOS, VERSION, muestra, preparar

TRATOS = ("Original", "Reconstrucción")
INICIOS = tuple(range(55, 97, 7))
FECHA = np.datetime64("2024-03-28")


def entrenar(ventas, completos, trato, carpeta):
    x, y, dias = preparar(ventas, completos, trato)
    x = x.astype("float32")
    real = ventas[:, 14:].ravel()
    ok = completos[:, 14:].ravel()
    diarios = []
    for inicio in INICIOS:
        ajuste = dias < inicio
        prueba = (dias >= inicio) & (dias < inicio+7) & ok
        modelo = MODELOS["LightGBM"]().set_params(n_jobs=4)
        modelo.fit(x[ajuste], y[ajuste])
        error = np.maximum(0, modelo.predict(x[prueba])) - real[prueba]
        fechas = dias[prueba]
        for d in range(inicio, inicio+7):
            e = error[fechas == d]
            if not len(e):
                raise ValueError("Día sin observaciones completas")
            diarios.append([len(e), abs(e).sum(), e.sum(), np.maximum(-e, 0).sum(),
                            np.maximum(e, 0).sum()])
        print(trato, FECHA+inicio, flush=True)
    # Conservar el modelo que efectivamente se evaluó en la última semana.
    modelo.booster_.save_model(str(carpeta / f"{trato}.txt"))
    return np.array(diarios)


def intervalo(a, b, largo, repeticiones=5000):
    """Diferencia de MAE, candidato menos referencia. Cada bloque conserva toda la red."""
    if not np.array_equal(a[:, 0], b[:, 0]):
        raise ValueError("Las series deben tener soporte común")
    rng = np.random.default_rng(17)
    inicios = rng.integers(len(a), size=(repeticiones, (len(a)+largo-1)//largo))
    idx = (inicios[:, :, None] + np.arange(largo)).reshape(repeticiones, -1)[:, :len(a)] % len(a)
    delta = (b[:, 1]-a[:, 1])[idx].sum(1) / a[idx, 0].sum(1)
    return np.quantile(delta, [0.025, 0.975]).tolist()


def metricas(datos):
    n, absoluto, suma, falta, sobra = datos.sum(axis=0)
    return dict(n=int(n), mae=absoluto/n, sesgo=suma/n,
                perdida={str(k): (k*falta+sobra)/n for k in (0.5, 1, 2, 4)})


def resumir(a, b):
    referencia, candidato = metricas(a), metricas(b)
    semanas = []
    for i in range(0, len(a), 7):
        semanas.append(dict(desde=str(FECHA+INICIOS[0]+i),
                            original=metricas(a[i:i+7]), reconstruccion=metricas(b[i:i+7])))
    return dict(original=referencia, reconstruccion=candidato, semanas=semanas,
                delta_mae=candidato["mae"]-referencia["mae"],
                intervalos={str(k): intervalo(a, b, k) for k in (3, 7, 14)})


def ejecutar(carpeta, por_bloque):
    carpeta.mkdir(parents=True, exist_ok=False)
    ventas, completos = muestra(por_bloque)
    a, b = [entrenar(ventas, completos, t, carpeta) for t in TRATOS]
    resultado = dict(datos=VERSION, series=len(ventas), semilla=17,
                     inicio=str(FECHA+55), fin=str(FECHA+96), **resumir(a, b))
    (carpeta/"informe.json").write_text(json.dumps(resultado, indent=2)+"\n", encoding="utf8")
    np.savez_compressed(carpeta/"diarios.npz", original=a, reconstruccion=b)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("carpeta", type=Path)
    parser.add_argument("--por-bloque", type=int, choices=[10, 50, 100, 500], default=10)
    args = parser.parse_args()
    ejecutar(args.carpeta, args.por_bloque)
