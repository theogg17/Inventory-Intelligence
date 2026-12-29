import unittest

import numpy as np
import pandas as pd

from estudios.m12 import medir


class Deriva(unittest.TestCase):
    def test_senal(self):
        x = np.linspace(0, 1, 2000)
        a = pd.DataFrame(dict(estable=x, cambia=x))
        b = pd.DataFrame(dict(estable=x, cambia=x+0.4))
        r = medir(a, b)
        self.assertFalse(r["estable"]["revisar"])
        self.assertTrue(r["cambia"]["revisar"])
