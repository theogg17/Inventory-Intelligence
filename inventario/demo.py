"""Cinco series ficticias para un proyecto Compose aislado y vacío."""
from datetime import timedelta

from inventario.api import Entrada, Resultado, ayer, conexion, monitoreo, observar, pronosticar


def simular():
    with conexion() as db:
        if db.execute("SELECT 1 FROM registro LIMIT 1").fetchone():
            raise ValueError("Usá una base vacía y separada de la operación.")
    fin = ayer()
    for caso in ("estable", "costos", "demanda", "quiebres", "pendientes"):
        historia = [50]*98
        for i in range(42):
            reciente = i >= 28
            d = fin-timedelta(days=41-i)
            falta = 10 if reciente and caso == "costos" else 40
            registro = pronosticar(Entrada(serie="demo_"+caso, fecha=d,
                                           historial=historia, falta=falta))
            quiebre = reciente and caso == "quiebres" and i % 2 == 0
            demanda = 100 if reciente and caso == "demanda" else 50
            if not (caso == "pendientes" and i >= 39):
                observar(registro["id"], Resultado(ventas=20 if quiebre else demanda,
                                                   hubo_quiebre=quiebre))
            # En la simulación conocemos la demanda latente incluso si faltó stock.
            historia = historia[1:] + [demanda]
    for s in monitoreo(fin)["series"]:
        print(s["serie"], s["estado"], s["alertas"], s["sin_evidencia"])


if __name__ == "__main__":
    simular()
