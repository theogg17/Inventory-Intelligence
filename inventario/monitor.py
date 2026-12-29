"""Vigilancia diaria de la política de panadería, sin modificar pedidos."""
from bisect import bisect_right
from datetime import date, timedelta
from statistics import mean, median, pstdev

TIPOS = ("sin_actividad", "huecos", "pendientes", "quiebres", "datos", "atipico",
         "error", "sesgo_persistente", "costos", "version")


def distancia(a, b):
    """Máxima distancia entre distribuciones acumuladas empíricas (KS)."""
    x, y = sorted(a), sorted(b)
    return max(abs(bisect_right(x, t)/len(x) - bisect_right(y, t)/len(y)) for t in x+y)


def cambio_residual(base, actual):
    """CUSUM bilateral iniciado al comienzo de la ventana actual."""
    centro, escala = mean(base), max(pstdev(base), 1.0)
    arriba = abajo = pico = 0.0
    for valor in actual:
        z = (valor-centro)/escala
        arriba = max(0., arriba + z - 0.5)
        abajo = max(0., abajo - z - 0.5)
        pico = max(pico, arriba, abajo)
    return pico


def resumen(filas):
    completos = [f for f in filas if f["quiebre"] == 0 and f["ventas"] is not None]
    errores = [f["pronostico"]-f["ventas"] for f in completos]
    recibidos = sum(f["ventas"] is not None for f in filas)
    return dict(costo_falta=median(f["falta"] for f in filas) if filas else None,
                costo_sobra=median(f["sobra"] for f in filas) if filas else None,
                dias=len(filas), pendientes=len(filas)-recibidos,
                tasa_quiebre=(recibidos-len(errores))/recibidos if recibidos else None,
                evaluables=len(errores), mae=mean(map(abs, errores)) if errores else None,
                sesgo=mean(errores) if errores else None,
                cuantil=median(f["falta"]/(f["falta"]+f["sobra"]) for f in filas) if filas else None)


def revisar(filas, corte):
    marca = (corte-timedelta(days=13)).isoformat()
    base = [f for f in filas if f["fecha"] < marca]
    actual = [f for f in filas if f["fecha"] >= marca]
    b, a = resumen(base), resumen(actual)
    alertas, faltan, medidas = [], [], {}
    if not actual or actual[-1]["fecha"] != corte.isoformat():
        alertas.append("sin_actividad")
    if filas:
        inicio = max(corte-timedelta(days=13), date.fromisoformat(filas[0]["fecha"]))
        if a["dias"] < (corte-inicio).days+1:
            alertas.append("huecos")
    if a["pendientes"]:
        alertas.append("pendientes")
    if len({f["version"] for f in filas}) > 1:
        alertas.append("version")
    if b["dias"] >= 20 and a["dias"] >= 10:
        cambia_nivel = any(abs(a[c]-b[c]) >= 0.25*b[c] for c in ("costo_falta", "costo_sobra"))
        if cambia_nivel or abs(a["cuantil"]-b["cuantil"]) >= 0.10-1e-12:
            alertas.append("costos")
    else:
        faltan.append("costos")
    if b["dias"]-b["pendientes"] >= 20 and a["dias"]-a["pendientes"] >= 10:
        if a["tasa_quiebre"]-b["tasa_quiebre"] >= 0.15:
            alertas.append("quiebres")
    else:
        faltan.append("quiebres")
    x, y = ([f["entrada"] for f in grupo if f["entrada"] is not None]
            for grupo in (base, actual))
    if len(x) >= 20 and len(y) >= 10:
        medidas["ks"] = distancia(x, y)
        if medidas["ks"] >= 0.5:
            alertas.append("datos")
        centro = median(x)
        mad = median(abs(i-centro) for i in x)
        if abs(y[-1]-centro) > 5*max(1., 1.4826*mad):
            alertas.append("atipico")
    else:
        faltan.append("datos")
    if b["evaluables"] >= 20 and a["evaluables"] >= 10:
        if a["mae"]-b["mae"] >= max(1., 0.25*b["mae"]):
            alertas.append("error")
        residuos = [[f["pronostico"]-f["ventas"] for f in grupo
                     if f["quiebre"] == 0 and f["ventas"] is not None] for grupo in (base, actual)]
        medidas["cusum"] = cambio_residual(*residuos)
        if medidas["cusum"] >= 5:
            alertas.append("sesgo_persistente")
    else:
        faltan.append("desempeno")
    return dict(referencia=b, reciente=a, indicadores=medidas, alertas=alertas,
                sin_evidencia=faltan, estado="revisar" if alertas else
                ("insuficiente" if faltan else "estable"))


def informe(db, corte):
    desde = (corte-timedelta(days=41)).isoformat()
    grupos = {}
    for f in db.execute("""SELECT r.serie, r.fecha, r.version, r.ventas, r.quiebre,
          r.falta, r.sobra, r.pronostico, e.entrada FROM registro r
          LEFT JOIN entradas e ON e.id=r.id
          WHERE r.fecha BETWEEN ? AND ? ORDER BY r.serie, r.fecha""", (desde, corte.isoformat())):
        grupos.setdefault(f["serie"], []).append(f)
    return [dict(serie=s, **revisar(filas, corte)) for s, filas in grupos.items()]


def exportar(grupos, rechazados):
    datos = {"inventario_series": len(grupos),
             "inventario_insuficientes": sum(bool(g["sin_evidencia"]) for g in grupos),
             "inventario_pendientes": sum(g["reciente"]["pendientes"] for g in grupos),
             "inventario_evaluables": sum(g["reciente"]["evaluables"] for g in grupos)}
    lineas = []
    for nombre, valor in datos.items():
        lineas.extend([f"# TYPE {nombre} gauge", f"{nombre} {valor}"])
    lineas.append("# TYPE inventario_alertas gauge")
    for tipo in TIPOS:
        n = sum(tipo in g["alertas"] for g in grupos)
        lineas.append(f'inventario_alertas{{tipo="{tipo}"}} {n}')
    lineas.append("# TYPE inventario_rechazos_total counter")
    for estado in (409, 422):
        lineas.append(f'inventario_rechazos_total{{estado="{estado}"}} {rechazados[estado]}')
    return "\n".join(lineas)+"\n"
