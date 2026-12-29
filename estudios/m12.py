"""Cambio de distribución entre la primera y última semana evaluada de M11."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from evidently import Report
from evidently.presets import DataDriftPreset

UMBRAL = 0.10


def medir(base, actual, html=None):
    reporte = Report([DataDriftPreset(method="wasserstein", threshold=UMBRAL)])
    resultado = reporte.run(reference_data=base, current_data=actual)
    if html:
        resultado.save_html(str(html))
    distancias = {m["config"]["column"]: float(m["value"]) for m in resultado.dict()["metrics"]
                  if "column" in m["config"]}
    if set(distancias) != set(base.columns):
        raise ValueError("Faltan columnas en Evidently")
    return {k: dict(distancia=d, revisar=d >= UMBRAL, media_inicial=float(base[k].mean()),
                    media_final=float(actual[k].mean())) for k, d in distancias.items()}


def analizar(ruta, html):
    with np.load(ruta) as datos:
        v, ok, p = (datos[k] for k in ("ventas", "completos", "original"))
        version = str(datos["version"])
    if v.shape[1] != 56 or v.shape != p.shape or ok.shape != v.shape or ok.dtype != bool:
        raise ValueError("Se espera el panel alineado de M11")
    a, b = slice(14, 21), slice(49, 56)
    pares = ok[:, a] & ok[:, b]
    n = pares.sum(1)
    incluir = n > 0

    def red(s):
        return pd.DataFrame(dict(venta_observada=v[:, s].mean(1),
                                 pronostico=p[:, s].mean(1),
                                 dias_con_quiebre=(~ok[:, s]).sum(1).astype(float)))

    def errores(s):
        e = p[:, s]-v[:, s]
        def promedio(x):
            return (x*pares).sum(1)[incluir]/n[incluir]
        return pd.DataFrame(dict(error_absoluto=promedio(abs(e)), sesgo=promedio(e)))

    return dict(version=version, series=len(v), series_pareadas=int(incluir.sum()),
                pares=int(n.sum()), umbral=UMBRAL, inicial="2024-05-22", final="2024-06-26",
                red=medir(red(a), red(b), html),
                completos=medir(errores(a), errores(b)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("ruta", type=Path)
    parser.add_argument("--html", type=Path, help="Reporte de las tres variables de la red")
    args = parser.parse_args()
    print(json.dumps(analizar(args.ruta, args.html), allow_nan=False, indent=2))
