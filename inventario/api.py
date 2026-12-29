"""Servicio privado de evaluación en paralelo para la panadería."""
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from fastapi.responses import PlainTextResponse
from inventario.monitor import exportar, informe
from typing import Annotated
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from inventario.motor import Costos, evaluar

RECHAZOS = {409: 0, 422: 0}
app = FastAPI(title="Inventory Intelligence · Panadería", version="1.0")
VERSION = os.getenv("REVISION", "local")
Unidad = Annotated[int, Field(strict=True, ge=0, le=10_000_000)]
Precio = Annotated[float, Field(gt=0, le=1e8, allow_inf_nan=False, strict=True)]


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")
    serie: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    fecha: date = Field(description="Día a pronosticar")
    historial: list[Unidad] = Field(min_length=98, max_length=98,
                                    description="98 demandas consecutivas hasta ayer")
    falta: Precio = 40
    sobra: Precio = 10


class Resultado(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ventas: Unidad
    hubo_quiebre: StrictBool


@contextmanager
def conexion():
    db = sqlite3.connect(os.getenv("BASE", "inventario.sqlite3"), timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS registro(
                id TEXT PRIMARY KEY, serie TEXT, fecha TEXT, version TEXT, modelo TEXT,
                pronostico REAL, pedido INTEGER, falta REAL, sobra REAL,
                ventas INTEGER, quiebre INTEGER, creado TEXT DEFAULT CURRENT_TIMESTAMP,
                recibido TEXT, UNIQUE(serie, fecha))""")
            db.execute("CREATE TABLE IF NOT EXISTS entradas(id TEXT PRIMARY KEY, entrada INTEGER NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS por_fecha ON registro(fecha)")
            yield db
    finally:
        db.close()


@app.get("/salud")
def salud():
    with conexion() as db:
        db.execute("SELECT id FROM registro LIMIT 1")
    return {"estado": "ok", "version": VERSION}


@app.post("/pronosticos", status_code=201)
def pronosticar(datos: Entrada):
    ganador, filas = evaluar(datos.historial, Costos(datos.falta, datos.sobra))
    f = next(r for r in filas if r["modelo"] == ganador and r["etapa"] == "mañana")
    registro = dict(id=uuid4().hex, serie=datos.serie, fecha=datos.fecha.isoformat(),
                    version=VERSION, modelo=ganador, pronostico=f["pronostico"],
                    pedido=f["pedido"], falta=datos.falta, sobra=datos.sobra)
    with conexion() as db:
        try:
            db.execute("""INSERT INTO registro
                (id,serie,fecha,version,modelo,pronostico,pedido,falta,sobra)
                VALUES (:id,:serie,:fecha,:version,:modelo,:pronostico,:pedido,:falta,:sobra)""",
                       registro)
            db.execute("INSERT INTO entradas VALUES (?,?)", (registro["id"], datos.historial[-1]))
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "Ya hay un pronóstico para esa serie y fecha") from exc
    return registro


@app.post("/pronosticos/{identificador}/resultado")
def observar(identificador: str, datos: Resultado):
    with conexion() as db:
        cambio = db.execute("""UPDATE registro SET ventas=?, quiebre=?, recibido=CURRENT_TIMESTAMP
            WHERE id=? AND ventas IS NULL""", (datos.ventas, datos.hubo_quiebre, identificador))
        if not cambio.rowcount:
            if not db.execute("SELECT 1 FROM registro WHERE id=?", (identificador,)).fetchone():
                raise HTTPException(404, "Pronóstico desconocido")
            raise HTTPException(409, "Resultado ya registrado")
    return {"id": identificador, "evaluable": not datos.hubo_quiebre}


@app.get("/metricas")
def metricas():
    with conexion() as db:
        filas = db.execute("""SELECT serie, version, modelo, COUNT(*) AS total,
            SUM(ventas IS NULL) AS pendientes, COUNT(CASE WHEN quiebre=1 THEN 1 END) AS censurados,
            COUNT(CASE WHEN quiebre=0 THEN 1 END) AS evaluables,
            AVG(CASE WHEN quiebre=0 THEN ABS(pronostico-ventas) END) AS mae,
            AVG(CASE WHEN quiebre=0 THEN pronostico-ventas END) AS sesgo,
            AVG(CASE WHEN quiebre=0 THEN
                falta*MAX(ventas-pedido,0)+sobra*MAX(pedido-ventas,0) END) AS costo_medio_simulado
            FROM registro GROUP BY serie, version, modelo ORDER BY serie, version, modelo""")
        return [dict(r) for r in filas]


@app.middleware("http")
async def contar_rechazos(request, call_next):
    respuesta = await call_next(request)
    if request.method == "POST" and respuesta.status_code in RECHAZOS:
        RECHAZOS[respuesta.status_code] += 1
    return respuesta


def ayer():
    return datetime.now(ZoneInfo("America/Montevideo")).date() - timedelta(days=1)


@app.get("/monitoreo")
def monitoreo(corte: date | None = None):
    fin = corte or ayer()
    if fin < date(1900, 1, 1):
        raise HTTPException(422, "Fecha de corte fuera de rango")
    with conexion() as db:
        return {"corte": fin, "series": informe(db, fin)}


@app.get("/metrics", response_class=PlainTextResponse)
def prometheus():
    with conexion() as db:
        return PlainTextResponse(exportar(informe(db, ayer()), RECHAZOS),
                                 media_type="text/plain; version=0.0.4; charset=utf-8")
