"""Sensibilidad descriptiva a penalizar más la subestimación."""
import json
from pathlib import Path


def perdida(mae, sesgo, falta=4, sobra=1):
    # e = estimación menos ventas ocultas. Partes positiva y negativa del error.
    return (falta * (mae - sesgo) + sobra * (mae + sesgo)) / 2


if __name__ == "__main__":
    datos = json.loads(Path("docs/fresh.json").read_text(encoding="utf-8"))
    for h in ("12", "16", "19"):
        for etapa in ("validacion", "prueba"):
            valores = {m: perdida(v["mae"], v["sesgo"]) for m, v in datos[h][etapa].items()}
            print(h, etapa, min(valores, key=valores.get), {m: round(v, 4) for m, v in valores.items()})
