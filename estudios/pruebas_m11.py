import unittest

import numpy as np

from estudios.m11 import dias, evaluar, limites, metricas, pedidos, perdida
from estudios.pronosticos_m11 import predecir


class PruebasM11(unittest.TestCase):
    def test_costos_y_cobertura(self):
        t = dias(np.array([[10, 10, 999]]), np.array([[True, True, False]]),
                 np.array([[8, 13, 0]]), 4)
        self.assertEqual(metricas(t), dict(perdida=5.5, falta=1, sobra=1.5, cobertura=0.5))

    def test_cuantil_con_empates(self):
        v = np.tile([0., 2, 4, 6, 8, 10, 12], (10, 3))
        p = pedidos(np.full_like(v, 6), v, v >= 0, 14)
        for salida, esperado in zip(p, [4, 6, 8, 10], strict=True):
            np.testing.assert_array_equal(salida, esperado)

    def test_sin_futuro_ni_censurados(self):
        rng = np.random.default_rng(17)
        v = rng.random((100, 21))
        pred = rng.random(v.shape)
        ok = v > 0.2
        base = pedidos(pred, v, ok, 14)
        v[~ok] = 300
        v[:, 14:] = 200
        ok[:, 14:] = False
        np.testing.assert_array_equal(pedidos(pred, v, ok, 14), base)

    def test_cotas_exactas(self):
        for venta in (0, 3, 9):
            for x, y in [(2., 6.), (6., 2.), (2., 2.)]:
                for k in (0.5, 4):
                    posibles = np.linspace(venta, 15, 101)
                    diferencia = perdida(posibles, x, k)-perdida(posibles, y, k)
                    np.testing.assert_allclose(limites(venta, False, x, y, k),
                                               [diferencia.min(), diferencia.max()])
                    np.testing.assert_allclose(limites(venta, True, x, y, k),
                                               [diferencia[0]]*2)

    def test_panel_constante(self):
        x = np.ones((2, 56))
        resultado = evaluar(x, x > 0, x, x)["4"]
        self.assertEqual(resultado["medidas"]["B"]["perdida"], 0)
        self.assertEqual(resultado["contrastes"]["A+ menos B"]["ic95"]["7"], [0, 0])
        with self.assertRaises(ValueError):
            evaluar(x, x < 0, x, x)

    def test_pronostico_no_anticipa_objetivo(self):
        x = np.random.default_rng(17).random((4, 97))
        copia = x.copy()
        copia[:, 90:] = 300
        for trato in ("Original", "Reconstrucción"):
            p = predecir(x, x > 0.2, trato)
            otro = predecir(copia, copia > 0.2, trato)
            np.testing.assert_array_equal(p[:, :50], otro[:, :50])

    def test_reproduccion_m9(self):
        import json
        from pathlib import Path
        m9 = json.loads(Path("docs/m9.json").read_text())
        m11 = json.loads(Path("docs/m11.json").read_text())
        self.assertEqual(m9["datos"], m11["datos"])
        self.assertEqual(m9["series"], m11["series"])
        self.assertEqual(m9["original"]["n"], m11["n"])
        for k, r in m11["principal"].items():
            for a, b in [("O", "original"), ("A", "reconstruccion")]:
                self.assertAlmostEqual(r["medidas"][a]["perdida"], m9[b]["perdida"][k])
            self.assertEqual(sum(s["n"] for s in r["semanas"]), m11["n"])
            for m, met in r["medidas"].items():
                self.assertAlmostEqual(met["perdida"], float(k)*met["falta"] + met["sobra"])
                promedio = sum(s["n"]*s["perdida"][m] for s in r["semanas"])/m11["n"]
                self.assertAlmostEqual(promedio, met["perdida"])
