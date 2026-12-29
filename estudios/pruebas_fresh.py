import unittest

import numpy as np

from estudios.costos import perdida
from estudios.fresh import estimar


class Recuperacion(unittest.TestCase):
    def setUp(self):
        self.hist = np.zeros((1, 3, 16))
        self.hist[0, :, 9] = [2, 4, 1]  # 15 h
        self.hist[0, :, 10] = [1, 5, 100]  # 16 h
        self.dias = np.array([[True, True, False]])
        self.visto = np.array([[3, 6]])

    def test_corte_y_exclusion(self):
        pred = estimar(self.hist, self.dias, self.visto, 16)
        np.testing.assert_array_equal(pred["Media"], [[3]])
        np.testing.assert_array_equal(pred["Mediana"], [[1]])
        np.testing.assert_array_equal(pred["Perfil proporcional"], [[3, 6]])

    def test_sin_historia_completa(self):
        pred = estimar(self.hist, self.dias & False, self.visto, 16)
        for valor in pred.values():
            self.assertTrue((valor == 0).all())

    def test_sin_ventas_previas_al_corte(self):
        self.hist[:, :, :10] = 0
        pred = estimar(self.hist, self.dias, self.visto, 16)
        np.testing.assert_array_equal(pred["Perfil proporcional"], [[3, 3]])

    def test_asimetria(self):
        errores = np.array([-5, 0, 2])
        self.assertAlmostEqual(perdida(abs(errores).mean(), errores.mean()), 22 / 3)
