# ¿Cuánto se habría vendido después de las 16?

[Inicio](../README.md) · [Código](../estudios/fresh.py) · [Resultados completos](fresh.json)

Si la última flauta se vende a las 16, la caja registra cero ventas después de esa hora. Para evaluar cómo reconstruir lo que falta, necesitamos un día en que sí sepamos qué ocurrió durante la tarde. Por eso tomamos jornadas con disponibilidad durante toda la franja estudiada y ocultamos las ventas a partir de una hora determinada. Después comparamos cada estimación con las ventas que guardamos aparte.

**Hallazgo práctico.** A las 16, la mediana y la media histórica tienen errores absolutos muy parecidos. Sin embargo, al sumar las estimaciones de todas las jornadas de prueba, la mediana se queda corta en un 21,8 % del volumen oculto y la media en un 10,4 %. Para planificar compras conviene mirar ambas medidas.

## M5 y M6 · Datos y controles

Procesamos las 50.000 combinaciones de producto y local de [FreshRetailNet-50K, de Dingdong-Inc](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K/tree/c374e85975c82816c495acfa904cc55ab14a47d3). El estudio usa ventas normalizadas entre las 06 y las 22, sin incluir las 22. Cada fila es una jornada de un producto en un local.

| Archivo | Jornadas | Con alguna hora sin stock | Horas sin stock sobre el total de horas |
|---|---:|---:|---:|
| Entrenamiento | 4.500.000 | 1.992.006 (44,27 %) | 19,88 % |
| Evaluación | 350.000 | 143.438 (40,98 %) | 18,11 % |

Una jornada con una sola hora de faltante cuenta como afectada, pero aporta únicamente una hora al último indicador. El código contrasta la suma de indicadores horarios con el conteo diario publicado. También comprueba las huellas SHA-256, el calendario de cada serie, la correspondencia entre archivos, las 24 posiciones por fila y los valores en la franja estudiada. Procesa 500 series por bloque.

## M7 · Experimento de ocultamiento

- **Ajuste** del 28 de marzo al 11 de junio de 2024, 76 días.
- **Validación** del 12 al 25 de junio. Se elige por hora el método con menor error absoluto medio (MAE) en 395.394 jornadas completas.
- **Prueba** del 26 de junio al 2 de julio. Con la elección congelada se recalculan los parámetros sobre los 90 días anteriores y se evalúan 206.562 jornadas completas. Los tres cortes reutilizan las mismas jornadas.

Para cada producto y local usamos solo días históricos sin faltantes en la franja. El método sin ajuste supone cero ventas adicionales. La media y la mediana inferior resumen lo vendido históricamente desde el corte hasta las 22. El perfil proporcional multiplica lo observado antes del corte por la razón histórica entre ventas posteriores y anteriores al corte. Si el denominador es cero se usa la media. Sin historia completa se estiman cero ventas adicionales.

### Error absoluto medio en prueba

Menor es mejor. Los valores están en la escala normalizada del proveedor. La negrita identifica al ganador de **validación**.

| Corte | Sin ajuste | Media | Mediana | Perfil proporcional |
|---|---:|---:|---:|---:|
| 12 h | 0,6580 | 0,2931 | **0,2937** | 0,3828 |
| 16 h | 0,3740 | 0,1979 | **0,1972** | 0,2234 |
| 19 h | 0,1233 | 0,0979 | **0,0896** | 0,1008 |

Al mediodía la media supera por poco a la mediana en prueba. Se mantiene la elección original para evitar elegir con los resultados finales. El error absoluto baja al final del día en parte porque queda menos por vender. A las 19 el error absoluto acumulado de la mediana todavía equivale al 72,69 % de las ventas ocultas, frente al 44,64 % al mediodía.

### ¿Y si quedarse corto pesa cuatro veces más?

Este análisis exploratorio se agregó después de observar el MAE. Usa la relación de costos de la panadería como escenario hipotético. Penaliza cada unidad subestimada con cuatro puntos y cada unidad sobreestimada con uno. Mide el error de reconstrucción, sin atribuir ahorros en pesos ni simular pedidos.

| Corte | Elegido por MAE | Elegido por pérdida 4 a 1 en validación | Pérdida en prueba del primero | Pérdida en prueba del segundo |
|---|---|---|---:|---:|
| 12 h | Mediana | Media | 0,9126 | 0,8344 |
| 16 h | Mediana | Media | 0,6154 | 0,5531 |
| 19 h | Mediana | Perfil proporcional | 0,3018 | 0,2468 |

Con error definido como estimación menos venta oculta, la pérdida media es 2,5 × MAE − 1,5 × sesgo medio. El [cálculo](../estudios/costos.py) usa los agregados redondeados del JSON. El sesgo relativo del ejemplo de las 16 se obtiene dividiendo el sesgo medio por la venta oculta media, equivalente al MAE sin ajuste.

## Límites y siguiente decisión

Los quiebres reales pueden coincidir con picos de demanda y reposiciones. Ocultar la tarde completa en jornadas abastecidas no reproduce necesariamente esos casos. Una semana de prueba tampoco respalda conclusiones de superioridad estadística. La próxima comparación debería fijar los costos de antemano, probar cortes asociados al ritmo de ventas y medir si corregir el historial mejora el pedido del día siguiente frente a usar las ventas sin corregir. Para aplicar el resultado en Uruguay se necesitan registros y márgenes locales.

## Reproducción desde la raíz del repositorio

Probado con Python 3.12. Las dependencias de este estudio son opcionales para la demo de panadería. La primera descarga requiere unos 115 MB. Los Parquet quedan en la carpeta local ignorada por Git.

```bash
python -m pip install -r requirements-fresh.txt
python -m estudios.fresh --descargar > corrida.json
python -m estudios.costos
python -m unittest -v test_inventario estudios.pruebas_fresh
```

Las ejecuciones siguientes pueden omitir `--descargar`. Compará `corrida.json` con [el informe publicado](fresh.json). El análisis de costos lee el informe publicado.

Datos de Dingdong-Inc bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Artículo de Wang y colaboradores](https://arxiv.org/abs/2505.16319). Los filtros, cortes simulados, cálculos e interpretaciones son propios del proyecto.
