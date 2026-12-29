"""Prueba HTTP contra una instancia de pruebas. Crea dos registros de ejemplo."""
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

from inventario.__main__ import leer
from pathlib import Path


def llamar(ruta, datos=None, estado=200):
    cuerpo = None if datos is None else json.dumps(datos).encode()
    peticion = Request("http://127.0.0.1:8000" + ruta, data=cuerpo,
                       headers={"Content-Type": "application/json"})
    try:
        respuesta = urlopen(peticion, timeout=5)
    except HTTPError as error:
        respuesta = error
    with respuesta:
        contenido = json.load(respuesta)
        if respuesta.status != estado:
            raise RuntimeError((ruta, respuesta.status, contenido))
        return contenido


if __name__ == "__main__":
    _, historial = leer(Path("ejemplos/panaderia.csv"))
    serie = "prueba_" + uuid4().hex
    datos = dict(serie=serie, fecha="2026-11-09", historial=historial)
    llamar("/pronosticos", dict(datos, historial=[0]), 422)
    llamar("/pronosticos/desconocido/resultado", dict(ventas=0, hubo_quiebre=True), 404)
    for dia, quiebre in [(9, False), (10, True)]:
        datos["fecha"] = f"2026-11-{dia:02d}"
        r = llamar("/pronosticos", datos, 201)
        if dia == 9:
            assert r["pedido"] == 68 and r["pronostico"] == 62.5
        llamar("/pronosticos", datos, 409)
        ruta = f"/pronosticos/{r['id']}/resultado"
        resultado = dict(ventas=65, hubo_quiebre=quiebre)
        llamar(ruta, resultado)
        llamar(ruta, resultado, 409)
        datos["historial"] = datos["historial"][1:] + [65]
    grupo = [m for m in llamar("/metricas") if m["serie"] == serie]
    assert sum(m["censurados"] for m in grupo) == 1
    assert sum(m["evaluables"] for m in grupo) == 1
    fila = next(m for m in grupo if m["evaluables"])
    assert fila["costo_medio_simulado"] == 30 and fila["mae"] == 2.5
    print("Verificación HTTP correcta", grupo)
    panel = llamar("/monitoreo?corte=2026-11-10")
    g = next(x for x in panel["series"] if x["serie"] == serie)
    assert g["estado"] == "insuficiente" and g["reciente"]["evaluables"] == 1
    with urlopen("http://127.0.0.1:8000/metrics", timeout=5) as respuesta:
        texto = respuesta.read().decode()
        assert 'inventario_rechazos_total{estado="409"}' in texto and serie not in texto
