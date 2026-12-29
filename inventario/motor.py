"""Pronósticos diarios y evaluación económica con origen móvil."""

from dataclasses import dataclass
from math import ceil, isfinite
from statistics import mean

MODELOS = {
    "Semana anterior": lambda h: h[-7],
    "Media semanal": lambda h: mean(h[-7:]),
    "Cuatro días equivalentes": lambda h: mean(h[-7::-7][:4]),
}
HISTORIA = 28
CALIBRACION = 28
VALIDACION = 28
PRUEBA = 14


@dataclass(frozen=True)
class Costos:
    falta: float = 40
    sobra: float = 10

    def __post_init__(self):
        if not all(isfinite(x) and x > 0 for x in (self.falta, self.sobra)):
            raise ValueError("Ambos costos deben ser positivos y finitos.")

    def perdida(self, demanda, pedido):
        return self.falta * max(demanda - pedido, 0) + self.sobra * max(pedido - demanda, 0)


def pedido(pronostico, errores, costos):
    """Cuantil empírico de la demanda aproximada por pronóstico + residuo."""
    q = costos.falta / (costos.falta + costos.sobra)
    margen = sorted(errores)[ceil(q * len(errores)) - 1]
    return max(0, round(pronostico + margen))


def evaluar(serie, costos=Costos()):
    if len(serie) < HISTORIA + CALIBRACION + VALIDACION + PRUEBA:
        raise ValueError("Se necesitan al menos 98 días consecutivos.")
    if any(type(x) is not int or x < 0 for x in serie):
        raise ValueError("La demanda debe expresarse en unidades enteras no negativas.")
    corte = len(serie) - PRUEBA
    inicio = corte - VALIDACION
    filas = []
    for nombre, modelo in MODELOS.items():
        errores = []
        for t in range(inicio - CALIBRACION, len(serie) + 1):
            estimacion = modelo(serie[t-HISTORIA:t])
            if t >= inicio:
                cantidad = pedido(estimacion, errores[-CALIBRACION:], costos)
                fila = dict(indice=t, modelo=nombre, pronostico=estimacion, pedido=cantidad)
                if t == len(serie):
                    filas.append(dict(fila, etapa="mañana"))
                    break
                d = serie[t]
                filas.append(dict(
                    fila, etapa="validación" if t < corte else "prueba",
                    demanda=d, error_absoluto=abs(d - estimacion),
                    faltantes=max(d - cantidad, 0), sobrantes=max(cantidad - d, 0),
                    costo=costos.perdida(d, cantidad),
                ))
            # El dato actual entra en la calibración recién para el próximo día.
            errores.append(serie[t] - estimacion)
    totales = {
        nombre: sum(f["costo"] for f in filas
                    if f["modelo"] == nombre and f["etapa"] == "validación")
        for nombre in MODELOS
    }
    return min(totales, key=totales.get), filas
