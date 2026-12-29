# Diseño técnico y protocolo de validación

[Volver al caso de la panadería](../README.md)

## Qué se compara

La unidad de análisis es un producto en una sucursal durante un día. Al cierre de cada jornada se decide la producción del día siguiente. Suponemos una sola tanda, sin inventario inicial, reposiciones, restricciones de horno ni arrastre de sobrantes. Con estas condiciones el stock objetivo coincide con la producción. Para productos con varios días de vida útil habría que modelar existencias, vencimientos y plazos de entrega.

El objeto de comparación es la combinación de un pronóstico y una política de producción. Todos los candidatos comparten la misma política y los mismos costos. La métrica principal es el costo acumulado. El MAE del pronóstico y los totales de unidades faltantes y sobrantes permiten explicar el resultado.

## Componentes implementados

| Componente | Responsabilidad |
|---|---|
| [Generador](../ejemplos/generar.py) | Construye 14 semanas con una base por día de la semana y ruido entero uniforme entre −12 y 12. Semilla 17. |
| [Interfaz](../inventario/__main__.py) | Lee un CSV, comprueba continuidad diaria, presenta resultados y exporta el detalle sin sobrescribir archivos. |
| [Motor](../inventario/motor.py) | Recibe cantidades y costos. Devuelve el nombre elegido y una fila por candidato y fecha evaluada, incluida la sugerencia siguiente. |
| [Pruebas](../test_inventario.py) | Verifican costos, cuantiles, fechas, desempate, separación temporal y resultados reproducibles. |

El motor funciona en memoria y no necesita acceso a archivos. Para agregar un candidato sencillo se registra en `MODELOS` una función que toma los últimos 28 valores y devuelve una predicción. Un modelo entrenado con varias sucursales requerirá una interfaz de ajuste y predicción por fecha de corte.

## Cronología del experimento

| Días del ejemplo | Uso |
|---|---|
| 1–28 | Historia inicial para los tres candidatos |
| 29–56 | Primeros 28 errores de predicción a un día |
| 57–84 | Validación y elección por costo total mínimo |
| 85–98 | Prueba con identidad del ganador congelada |
| 99 | Sugerencia sin resultado observado |

Si la serie es más larga, se usan los últimos 98 días. Cada pronóstico utiliza exclusivamente observaciones anteriores. Los errores de la prueba ya observados pueden actualizar el margen del día siguiente. Nunca intervienen en la elección del ganador. En caso de empate se respeta el orden de registro, comenzando por la semana anterior.

La validación reproduce decisiones diarias sucesivas. No equivale a pronosticar dos semanas de una sola vez. Si se cambian modelos o parámetros tras mirar los resultados finales, se necesita un nuevo período de prueba.

## De pronóstico a decisión

Sea D la demanda y Q la producción. Con costos positivos de faltante y excedente, la pérdida diaria es

```text
costo = falta × max(D − Q, 0) + sobra × max(Q − D, 0)
```

En el problema de inventario de un período, se busca el cuantil de la demanda correspondiente a `falta / (falta + sobra)`. Con los supuestos de la demo es 0,80.

Para cada candidato se ordenan los últimos 28 errores con signo, calculados como demanda menos pronóstico. Se toma el de posición 23 contando desde uno, porque el techo de 28 × 0,80 es 23. Se suma al pronóstico, se redondea al entero más cercano con empates al par y se impone un mínimo de cero. Es una aproximación que supone que esos errores representan el riesgo de mañana. Con solo 28 errores la cobertura puede ser inestable.

El CSV de detalle identifica la etapa y marca el modelo elegido retrospectivamente. La fila de mañana deja vacíos los resultados todavía desconocidos. La tabla de prueba muestra todos los modelos para auditoría.

## Avance de los experimentos

Los puntos 1 y 2 tienen una [primera implementación y resultados](demanda.md) independiente del motor de panadería. El [experimento M8](m8.md) inicia el punto 3. Quedan pendientes la ampliación de predictores y el punto 4.

1. **Demanda censurada.** Usar [FreshRetailNet-50K de Dingdong-Inc](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K) y su [artículo](https://arxiv.org/abs/2505.16319). El conjunto tiene ventas normalizadas y estados horarios de stock. Requiere un adaptador para cantidades continuas y ventanas compatibles con su historial de 90 días más 7 de evaluación. Mantener costos relativos separados de los pesos uruguayos de la demo.
2. **Validar la recuperación.** Ocultar ventas a partir de distintas horas en días con disponibilidad completa. Comparar ventas truncadas, perfiles horarios e imputación predictiva contra el total conocido. Informar sesgo y error por hora de corte. Los quiebres reales pueden concentrarse en días de demanda alta, algo que el ejercicio artificial podría no reproducir.
3. **Comparar modelos.** Agregar regresión regularizada y árboles con pérdida cuantílica. Usar únicamente promociones conocidas al cierre y pronósticos meteorológicos disponibles a esa hora. Separar ajuste de parámetros, selección y prueba final.
4. **Medir la incertidumbre.** Con más semanas, comparar diferencias diarias de costo mediante remuestreo por bloques de fechas que conserve juntas las sucursales. Contrastar selección global y por segmento contra una regla sencilla. Evaluar también la sensibilidad a los costos y al nivel de servicio mínimo acordado con el negocio.

La versión actual permite comparar alternativas bajo supuestos explícitos. Para medir un efecto comercial hace falta observar la operación real y diseñar un piloto con un grupo de comparación.
