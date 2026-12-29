import json
import unittest
from pathlib import Path

import numpy as np

from estudios.m8 import preparar, TRATOS


class Ensayo(unittest.TestCase):
    def test_sin_futuro(self):
        ventas = np.arange(40, dtype=float).reshape(1, 40)
        completos = ventas % 3 != 0
        for trato in TRATOS:
            x, _, d = preparar(ventas, completos, trato)
            copia = ventas.copy()
            copia[:, 22:] = 9999
            otro, _, _ = preparar(copia, completos, trato)
            np.testing.assert_array_equal(x[d <= 22], otro[d <= 22])

    def test_reconstruccion_y_exclusion(self):
        ventas = np.full((1, 18), 6.0)
        ventas[:, 14] = 1
        completos = ventas == 6
        x, y, _ = preparar(ventas, completos, "Reconstrucción")
        self.assertEqual(y[0], 6)
        self.assertEqual(x[1, 13], 6)
        x, y, _ = preparar(ventas, completos, "Exclusión")
        self.assertTrue(np.isnan(y[0]))
        self.assertEqual(x[1, 13], 6)

    def test_informe(self):
        informe = json.loads(Path("docs/m8.json").read_text(encoding="utf8"))
        tabla = informe["resultados"]
        self.assertEqual(len(tabla), 18)
        self.assertEqual(informe["elegido"], min(tabla, key=lambda k: tabla[k]["validacion"]["mae"]))
        for etapa in ("validacion", "prueba"):
            self.assertEqual(len({fila[etapa]["n"] for fila in tabla.values()}), 1)
