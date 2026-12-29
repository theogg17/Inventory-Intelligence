# Inventory Intelligence

**¿Cuántos panes conviene hornear mañana?** Un proyecto de selección y validación de modelos para supermercados, explicado a partir de una panadería ficticia de Montevideo.

Al cierre del domingo, la encargada tiene que decidir cuántos panes flauta preparar para el lunes. Si se agotan a media tarde, pierde ventas. Si sobran al cierre, parte de lo producido pierde su valor. ¿Le conviene repetir la cantidad del lunes pasado, mirar la última semana o promediar los últimos cuatro lunes?

Este proyecto compara esas tres reglas con las mismas fechas y los mismos costos. Primero estima la demanda. Después calcula cuánto producir según el costo de equivocarse en cada dirección. Finalmente, elige una regla y comprueba cómo le habría ido en días que quedaron fuera de la selección.

> **Caso de panadería.** Los 98 días y los costos en pesos uruguayos son simulados. El ejemplo permite estudiar el método. Todavía falta validarlo con datos de una sucursal real.

## ¿Cambiaríamos de modelo?

En [M9](docs/m9.md) ampliamos el análisis a 50.000 series. Reconstruir la demanda redujo el error en dos de seis semanas. En el conjunto del período el error subió un 0,33 %. Si subestimar se penaliza cuatro veces más que sobreestimar, la pérdida simulada baja un 12,25 %. La decisión depende de cuánto cuesta cada error y queda pendiente un piloto local.

### ¿Y si ajustamos el pedido en vez de cambiar el pronóstico?

En [M11](docs/m11.md) ajustamos el pedido según cuánto cuesta quedarse corto. Con costos de 4 a 1, ajustar sobre las ventas originales redujo la pérdida simulada un **11,06 %** frente a reconstruir sin ajuste en los días completos. Esa estrategia también gana al considerar los límites posibles en días con faltantes. Combinar ambas técnicas mejoró otro 4,50 % en días completos, aunque la ventaja podría revertirse en el panel total. Proponemos probar ambas en paralelo.

## Monitoreo diario

[Probar el tablero de Grafana con cinco series simuladas](docs/m12.md). Prometheus revisa la API, los resultados pendientes, los costos y el deterioro de los pronósticos. En el análisis histórico independiente de M11 con Evidently, el error absoluto medio creció un 10,8 % entre dos semanas comparables. El informe explica qué investigar antes de reentrenar.

## Otras formas de explorar el proyecto

- [Reproducir la comparación y registrar modelos en MLflow](docs/m10.md). Revisar métricas, recuperar versiones y auditar la decisión.

- [Probar la API con Docker](docs/operacion.md). Registrar un pronóstico, informar cuánto se vendió y consultar errores y costos simulados. El servicio usa las tres reglas de panadería.
- [Comparar 18 alternativas con datos reales](docs/m8.md). En una muestra de 1.000 series, LightGBM con reconstrucción redujo el error absoluto medio un 0,82 % frente a LightGBM sin corrección. También sobreestimó más. Mantenemos el candidato en evaluación.

[Pruebas automáticas en GitHub Actions](https://github.com/theogg17/Inventory-Intelligence/actions) · [Resultados reproducibles](docs/m8.json)

## ¿Qué pasa cuando se agota el producto?

En un segundo experimento usamos **4.850.000 registros reales de FreshRetailNet-50K**. Ocultamos parte de las ventas en días con stock para comprobar si podíamos reconstruirlas. A las 16, la mediana histórica obtuvo el menor error absoluto en validación. Cuando dimos cuatro veces más peso a quedarse corto, la elección cambió a la media.

[Ver el experimento, las tablas y cómo reproducirlo](docs/demanda.md). Las ventas están normalizadas y los cortes son simulados. Los pesos uruguayos de la panadería corresponden exclusivamente al ejemplo siguiente.

## Una decisión en la panadería

Supongamos que cada pan que falta representa $40 de margen perdido y cada sobrante cuesta $10 netos de lo que se pueda recuperar. Si llegan pedidos por 100 panes, producir 95 cuesta $200 en ventas perdidas medidas por su margen. Producir 108 cuesta $80 en excedentes. Aunque 95 está más cerca de 100, en este caso conviene producir 108.

En el ejemplo, para el lunes 9 de noviembre de 2026 el modelo estima **62,5 panes** y recomienda **hornear 68**. La diferencia cubre parte del riesgo de quedarse corto. Si invertimos los costos, la recomendación baja a **55 panes** con el mismo pronóstico.

## ¿Cómo sabemos qué regla elegir?

Reservamos 28 días para elegir la regla de menor costo y los 14 siguientes para comprobar su desempeño. Cada noche se actualiza el historial con lo que pasó ese día. La regla elegida queda fija durante la prueba.

| Regla | Costo en 28 días de selección | Costo en 14 días de prueba | Panes faltantes en prueba | Panes sobrantes en prueba |
|---|---:|---:|---:|---:|
| Repetir el mismo día de la semana anterior | $4.000 | $1.760 | 9 | 140 |
| Promediar los últimos 7 días | $7.680 | $3.820 | 20 | 302 |
| **Promediar el mismo día de las últimas 4 semanas** | **$3.200** | **$1.060** | **0** | **106** |

La regla elegida costó **$700 menos** que repetir la semana anterior durante la prueba. Hubo 9 faltantes menos y 34 sobrantes menos. Para comparar reglas, leé cada columna de arriba hacia abajo. El simulador genera una demanda con un patrón semanal marcado, por lo que favorece a las reglas que lo aprovechan. Dos semanas de prueba no alcanzan para generalizar el resultado.

## Probarlo en tu computadora

Se necesita Python 3.10 o posterior. El ejemplo usa únicamente la biblioteca estándar.

```bash
git clone https://github.com/theogg17/Inventory-Intelligence.git
cd Inventory-Intelligence
python -m inventario
```

Para invertir los costos, guardar el detalle diario en un archivo nuevo o ejecutar las pruebas, usá estos comandos por separado.

```bash
python -m inventario --falta 10 --sobra 40
python -m inventario --detalle resultados.csv
python -m unittest -v
```

La columna **MAE** indica por cuántos panes se equivoca el pronóstico en promedio, sin importar la dirección del error. Las columnas de faltantes, sobrantes y costo corresponden a la cantidad que se decidió producir.

## Llevarlo a un supermercado uruguayo

1. **Elegir un producto y un local.** Empezaría con un pan de venta diaria que se produce en una sola tanda, sin stock del día anterior.
2. **Reconstruir la demanda.** Cruzaría ventas de caja con producción, devoluciones, descartes y horas sin stock. Si a las 16 se vendió el último pan, la caja no dice cuántos clientes quisieron comprar después.
3. **Acordar los costos con la encargada.** Estimar el margen que efectivamente se pierde si el cliente compra otro producto y cuánto se recupera al rebajar un sobrante.
4. **Probar sin modificar la producción.** Guardar cada sugerencia antes de abrir y registrar la decisión del equipo. Revisar faltantes, merma y promociones antes de diseñar un piloto controlado.

Para ensayar con otra serie, prepará un CSV como [el del ejemplo](ejemplos/panaderia.csv) con las columnas `fecha,demanda`, fechas AAAA-MM-DD y al menos 98 días consecutivos en orden. Usá unidades enteras no negativas de un único producto y local. Las ventas con faltantes requieren tratamiento previo. Evitá subir datos comerciales al repositorio.

```bash
python -m inventario datos/mi_serie.csv --falta 35 --sobra 12
```

## Arquitectura y próximos pasos

```mermaid
flowchart TD
    A["Historial diario"] --> B["Control de fechas y cantidades"]
    B --> C["Tres pronósticos para mañana"]
    C --> D["Ajuste por riesgo y costos"]
    D --> E["Comparación en 28 días"]
    E --> F["Prueba independiente de la selección"]
    F --> G["Cantidad sugerida y detalle diario"]
```

- [Diseño técnico y protocolo de validación](docs/arquitectura.md)
- [Motor de comparación](inventario/motor.py) y [pruebas automatizadas](test_inventario.py)
- [Generador de datos de ejemplo](ejemplos/generar.py)

El [estudio de demanda oculta](docs/demanda.md) ya se puede ejecutar por separado. El [estudio M8](docs/m8.md) mide el efecto de corregir el historial sobre el pronóstico de mañana.
