import unittest

import numpy as np

from estudios.control import diagnostico
from estudios.m9 import intervalo, resumir


class Validacion(unittest.TestCase):
    def setUp(self):
        self.a = np.tile([10., 20, 0, 10, 10], (42, 1))
        self.b = np.tile([10., 10, 0, 5, 5], (42, 1))

    def test_pareado(self):
        self.assertEqual(intervalo(self.a, self.a, 7), [0, 0])
        self.assertEqual(intervalo(self.a, self.b, 7), [-1, -1])
        self.b[2, 0] = 8
        with self.assertRaises(ValueError):
            intervalo(self.a, self.b, 7)

    def test_ponderacion(self):
        self.a[0] *= 2
        self.b[0] *= 2
        r = resumir(self.a, self.b)
        self.assertEqual(r["original"]["mae"], 2)
        self.assertEqual(r["original"]["perdida"]["4"], 5)
        self.assertEqual(len(r["semanas"]), 6)

    def test_revision(self):
        r = dict(series=10, **resumir(self.a, self.b))
        self.assertEqual(diagnostico(r)["estado"], "revisar")
        r["reconstruccion"]["sesgo"] = 1
        self.assertEqual(diagnostico(r)["estado"], "retener")

    def test_cobertura(self):
        self.a[-7:] *= 0.8
        self.b[-7:] *= 0.8
        d = diagnostico(dict(series=10, **resumir(self.a, self.b)))
        self.assertAlmostEqual(d["cambio_cobertura_pp"], -20)
        self.assertEqual(d["estado"], "retener")
