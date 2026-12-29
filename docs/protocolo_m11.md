# M11 · Diseño previo a comparar los pedidos ajustados

Antecedente conocido al diseñar este análisis retrospectivo, [M9](m9.md). Se reutilizan las mismas fechas. No hay una muestra temporal nueva que confirme el hallazgo.

## Decisión y comparación principal

Producir una vez al día sin stock inicial ni arrastre. La pérdida por jornada es el faltante multiplicado por k más el sobrante. El escenario principal fija k = 4 como en M9. Se estudian también 0,5, 1 y 2. Son supuestos de costo relativo.

- O conserva ventas originales y pide el pronóstico.
- A reconstruye las ventas como en M8 y pide el pronóstico.
- B conserva ventas originales y ajusta el pedido por costo.
- A+ reconstruye las ventas y ajusta el pedido con el mismo procedimiento que B.

El contraste principal es A+ menos B. Aísla el aporte de reconstruir cuando ambos tratamientos pueden optimizar el pedido. El contraste A menos B responde a la comparación directa planteada. O y A reproducen los controles de M9. Medimos la pérdida media por jornada evaluable con la misma máscara. Una diferencia negativa favorece la primera estrategia del contraste.

## Información disponible

El panel tiene 50.000 series. Ajustar dos LightGBM sobre historia creciente cada siete días. Generar predicciones diarias del 8 de mayo al 2 de julio de 2024. Usar las primeras dos semanas para iniciar la calibración y las seis siguientes para evaluar. Cada día solo se conocen las ventas y estados de stock anteriores.

Al inicio de cada semana agrupar los pronósticos previos por deciles de nivel de demanda estimada para cada modelo. Sumar al pronóstico el cuantil empírico k/(k+1) de los errores con signo (venta menos pronóstico) de los 14 días previos en su grupo, solo en jornadas sin quiebre. Aplicar piso cero y conservar cantidades continuas normalizadas. Sin suficientes datos en un grupo (menos de 30), usar el conjunto completo de calibración. Como sensibilidad, repetir con siete días y con un ajuste único para toda la red.

## Incertidumbre y alcance

Remuestrear 5.000 veces bloques circulares de siete fechas con todos los locales juntos y los errores emparejados. Mostrar intervalos percentiles al 95 %, sensibilidad a bloques de 3 y 14 días y resultados por semana. Solo hay seis semanas. Los contrastes secundarios son exploratorios.

Cuando hubo quiebre, las ventas solo fijan un mínimo para la demanda. Calcular límites de la diferencia de pérdida usando todos los registros. Si al variar la demanda desconocida cambia el ganador posible, no extrapolar a la cadena completa. Si el intervalo principal incluye cero, preferir la alternativa más sencilla para el piloto sin declarar equivalencia. En ningún caso desplegar automáticamente.
