"""Genera ventas sin restricciones de stock para una panadería ficticia."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

azar = random.Random(17)
with Path(__file__).with_name("panaderia.csv").open("w", encoding="utf-8", newline="") as salida:
    tabla = csv.writer(salida, lineterminator="\n")
    tabla.writerow(["fecha", "demanda"])
    for i in range(98):
        dia = date(2026, 8, 3) + timedelta(days=i)
        base = [65, 62, 67, 69, 81, 105, 92][dia.weekday()]
        tabla.writerow([dia, base + azar.randint(-12, 12)])
