"""Experimento factorial de pronóstico a un día, sin reentrenar en prueba."""
import json

import numpy as np

from lightgbm import LGBMRegressor
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge

from estudios.fresh import VERSION, bloques, obtener

def catboost_regressor(**opciones):
    from catboost import CatBoostRegressor
    return CatBoostRegressor(**opciones)


TRATOS = ("Original", "Exclusión", "Reconstrucción")
MODELOS = {
    "Semanal": None,
    "Ridge": lambda: Ridge(alpha=1),
    "Random Forest": lambda: RandomForestRegressor(
        n_estimators=30, max_depth=10, min_samples_leaf=10, random_state=17, n_jobs=2),
    "LightGBM": lambda: LGBMRegressor(
        n_estimators=80, random_state=17, verbosity=-1, n_jobs=2, deterministic=True,
        force_col_wise=True),
    "CatBoost": lambda: catboost_regressor(
        iterations=80, depth=6, random_seed=17, thread_count=2, verbose=False,
        allow_writing_files=False),
    "Cuantílica P50": lambda: HistGradientBoostingRegressor(
        loss="quantile", quantile=0.5, max_iter=80, early_stopping=False, random_state=17),
}


def muestra(por_bloque=10):
    rng = np.random.default_rng(17)
    ventas, completos = [], []
    a = bloques(obtener("train", True), "2024-03-28", 90)
    b = bloques(obtener("eval", True), "2024-06-26", 7)
    for (ids, x, s), (otros, y, t) in zip(a, b, strict=True):
        if ids != otros:
            raise ValueError("Panel desalineado")
        i = rng.choice(len(ids), por_bloque, replace=False)
        ventas.append(np.concatenate([x[i], y[i]], axis=1).sum(axis=2))
        completos.append(np.concatenate([s[i], t[i]], axis=1) == 0)
    return np.vstack(ventas), np.vstack(completos)


def preparar(ventas, completos, trato):
    # Cada fila usa los 14 días anteriores. El objetivo queda separado.
    serie = ventas.copy()
    if trato == "Exclusión":
        serie[~completos] = np.nan
    if trato == "Reconstrucción":
        for d in range(1, ventas.shape[1]):
            ventana = slice(max(d-28, 0), d)
            ok = completos[:, ventana]
            media = (ventas[:, ventana] * ok).sum(1) / np.maximum(1, ok.sum(1))
            serie[:, d] = np.where(completos[:, d], ventas[:, d],
                                   np.maximum(ventas[:, d], media))
    h = np.lib.stride_tricks.sliding_window_view(serie, 15, axis=1)[:, :, :-1]
    media = np.nansum(h, axis=2) / np.maximum(1, np.isfinite(h).sum(axis=2))
    limpio = np.where(np.isnan(h), media[:, :, None], h)
    dias = np.broadcast_to(np.arange(14, ventas.shape[1]), h.shape[:2])
    x = np.dstack([limpio, media, limpio.std(axis=2), (dias+3) % 7])
    return x.reshape(-1, x.shape[-1]), serie[:, 14:].ravel(), dias.ravel()


def comparar(ventas, completos):
    tablas = {}
    real = ventas[:, 14:].ravel()
    ok = completos[:, 14:].ravel()
    for trato in TRATOS:
        x, objetivo, dias = preparar(ventas, completos, trato)
        for nombre, crear in MODELOS.items():
            fila = tablas[f"{nombre} / {trato}"] = {}
            for etapa, inicio, fin in (("validacion", 76, 90), ("prueba", 90, 97)):
                ajuste = (dias < inicio) & np.isfinite(objetivo)
                evaluar = (dias >= inicio) & (dias < fin) & ok
                if crear is None:
                    pred = x[evaluar, 7]
                else:
                    modelo = crear().fit(x[ajuste], objetivo[ajuste])
                    pred = np.maximum(0, modelo.predict(x[evaluar]))
                error = pred - real[evaluar]
                fila[etapa] = dict(n=int(error.size), mae=round(abs(error).mean(), 8),
                                  sesgo=round(error.mean(), 8),
                                  wape=round(abs(error).sum()/real[evaluar].sum(), 8))
    ganador = min(tablas, key=lambda k: tablas[k]["validacion"]["mae"])
    return dict(datos=VERSION, semilla=17, series=len(ventas), elegido=ganador, resultados=tablas)


if __name__ == "__main__":
    print(json.dumps(comparar(*muestra()), indent=2, ensure_ascii=False))
