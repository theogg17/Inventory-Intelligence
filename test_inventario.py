import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from inventario.__main__ import leer
from inventario.motor import Costos, evaluar, pedido


class PruebasInventario(unittest.TestCase):
    def test_costos_asimetricos(self):
        self.assertEqual(Costos().perdida(100, 90), 400)
        self.assertEqual(Costos().perdida(100, 108), 80)

    def test_cuantil(self):
        self.assertEqual(pedido(10, [-3, -2, 0, 2, 5], Costos()), 12)
        self.assertEqual(pedido(10, [-3, -2, 0, 2, 5], Costos(10, 40)), 7)
        self.assertEqual(pedido(1, [-5], Costos()), 0)

    def test_constante_y_desempate(self):
        ganador, filas = evaluar([8] * 98)
        self.assertEqual(ganador, "Semana anterior")
        self.assertTrue(all(f["pedido"] == 8 for f in filas))

    def test_prueba_no_selecciona_y_no_hay_anticipacion(self):
        serie = [i % 7 for i in range(98)]
        nombre, base = evaluar(serie)
        otro, cambio = evaluar(serie[:-14] + [500] * 14)
        self.assertEqual(nombre, otro)
        for a, b in zip(base, cambio, strict=True):
            if a["indice"] <= 84:
                self.assertEqual(a["pedido"], b["pedido"])
                self.assertEqual(a["pronostico"], b["pronostico"])

    def test_dias_equivalentes(self):
        _, filas = evaluar(list(range(98)))
        self.assertEqual(filas[-1]["pronostico"], (91 + 84 + 77 + 70) / 4)

    def test_datos_invalidos(self):
        for serie in ([1] * 97, [-1] * 98, [1.5] * 98):
            with self.assertRaises(ValueError):
                evaluar(serie)
        for costo in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                Costos(costo, 1)

    def test_fechas(self):
        with TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "datos.csv"
            for dia in ("01", "03"):
                ruta.write_text(f"fecha,demanda\n2026-01-01,10\n2026-01-{dia},7\n")
                with self.assertRaises(ValueError):
                    leer(ruta)

    def test_ejemplo(self):
        _, serie = leer(Path("ejemplos/panaderia.csv"))
        elegido, filas = evaluar(serie)
        self.assertEqual(elegido, "Cuatro días equivalentes")
        prueba = [f for f in filas if f["modelo"] == elegido and f["etapa"] == "prueba"]
        self.assertEqual(len(prueba), 14)
        self.assertEqual(sum(f["costo"] for f in prueba), 1060)


if __name__ == "__main__":
    unittest.main()
