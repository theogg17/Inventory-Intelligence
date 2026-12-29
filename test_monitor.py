import os
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from inventario.api import Entrada, conexion, monitoreo, pronosticar
from inventario.monitor import distancia, revisar, exportar

FIN = date(2026, 11, 10)


class Monitor(unittest.TestCase):
    def setUp(self):
        self.filas = [dict(fecha=(FIN-timedelta(days=41-i)).isoformat(), entrada=50,
                           version="v1", ventas=50, quiebre=0, pronostico=50,
                           falta=40, sobra=10) for i in range(42)]

    def evaluar(self):
        return revisar(self.filas, FIN)

    def test_estable(self):
        self.assertEqual(self.evaluar()["estado"], "estable")
        self.assertEqual(distancia([1, 2, 2], [1, 2, 2]), 0)

    def test_desplazamiento(self):
        for f in self.filas[-14:]:
            f.update(entrada=90, ventas=90)
        r = self.evaluar()
        self.assertEqual(set(r["alertas"]), {"datos", "atipico", "error", "sesgo_persistente"})
        self.assertEqual(r["indicadores"]["ks"], 1)
        self.assertEqual(r["reciente"]["sesgo"], -40)

    def test_solo_costos(self):
        for f in self.filas[-14:]:
            f.update(falta=10)
        self.assertEqual(self.evaluar()["alertas"], ["costos"])

    def test_mismo_cuantil_mayores_costos(self):
        for f in self.filas[-14:]:
            f.update(falta=80, sobra=20)
        self.assertEqual(self.evaluar()["alertas"], ["costos"])

    def test_quiebres_y_pendientes(self):
        for f in self.filas[-6:]:
            f.update(quiebre=1, ventas=2)
        self.filas[-1].update(ventas=None, quiebre=None)
        r = self.evaluar()
        self.assertEqual(r["reciente"]["mae"], 0)
        self.assertEqual(set(r["alertas"]), {"quiebres", "pendientes"})
        self.assertIn("desempeno", r["sin_evidencia"])

    def test_sin_entradas_historicas(self):
        for f in self.filas:
            f.update(entrada=None)
        self.assertEqual(self.evaluar()["sin_evidencia"], ["datos"])

    def test_huecos(self):
        self.filas.pop()
        self.assertEqual(set(self.evaluar()["alertas"]), {"huecos", "sin_actividad"})

    def test_sql_y_privacidad(self):
        with tempfile.TemporaryDirectory() as ruta, patch.dict(os.environ, BASE=ruta+"/test.db"):
            for d in [0, 1, 42]:
                pronosticar(Entrada(serie="local_privado", fecha=FIN-timedelta(days=d),
                                    historial=[12]*98))
            with conexion() as db:
                self.assertEqual(db.execute("SELECT entrada FROM entradas LIMIT 1").fetchone()[0], 12)
            grupos = monitoreo(FIN)["series"]
            self.assertEqual(grupos[0]["reciente"]["pendientes"], 2)
            self.assertEqual(grupos[0]["referencia"]["dias"], 0)
            self.assertEqual(monitoreo(FIN-timedelta(days=1))["series"][0]["reciente"]["dias"], 1)
            texto = exportar(grupos, {409: 2, 422: 1})
            self.assertIn('inventario_alertas{tipo="pendientes"} 1', texto)
            self.assertNotIn("local_privado", texto)
