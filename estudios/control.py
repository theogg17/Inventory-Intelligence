"""Reglas de revisión para el laboratorio. No modifican la API de panadería."""


def diagnostico(informe):
    base = informe["original"]
    candidato = informe["reconstruccion"]
    motivos = []
    if informe["intervalos"]["7"][1] >= 0:
        motivos.append("La mejora en MAE no es concluyente con bloques de siete días.")
    if abs(candidato["sesgo"]) > abs(base["sesgo"]):
        motivos.append("Aumenta el sesgo absoluto.")
    if candidato["perdida"]["4"] >= base["perdida"]["4"]:
        motivos.append("No reduce la pérdida con penalización 4 a 1.")
    semanas = informe["semanas"]
    previas = semanas[:-1]
    referencia = sum(s["original"]["n"] for s in previas) / (7 * len(previas) * informe["series"])
    actual = semanas[-1]["original"]["n"] / (7 * informe["series"])
    delta = 100 * (actual - referencia)
    if abs(delta) >= 5:
        motivos.append("La cobertura evaluable cambió al menos cinco puntos porcentuales.")
    return dict(estado="retener" if motivos else "revisar", motivos=motivos,
                cambio_cobertura_pp=delta,
                semanas_favorables=sum(s["reconstruccion"]["mae"] < s["original"]["mae"]
                                       for s in semanas))
