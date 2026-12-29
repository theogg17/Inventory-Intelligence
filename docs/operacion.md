# Operación local y en una VPS

[Inicio](../README.md) · [Experimento M8](m8.md) · [Historial de pruebas](https://github.com/theogg17/Inventory-Intelligence/actions)

## Dos tareas con necesidades distintas

El servicio **api** ejecuta las tres reglas de panadería sobre 98 días de demanda en unidades. La tarea **estudio** entrena y compara 18 combinaciones sobre datos normalizados externos. Se puede apagar el equipo de investigación y dejar la API funcionando. Cambiar de modelo requiere una decisión explícita.

Docker construye cada imagen a partir del mismo [Dockerfile](../Dockerfile). Compose configura procesos, puertos y volúmenes persistentes. GitHub Actions construye imágenes y hace pruebas al subir cambios. Una VPS es la computadora remota que puede mantener el servicio encendido. AWS Lightsail es una opción de alojamiento. Ningún comando del proyecto crea recursos de AWS.

## Levantar la API

Con Git, Docker y Compose v2 instalados, desde una terminal de Linux, macOS o WSL con contenedores Linux, ejecutá los siguientes comandos.

```bash
git clone https://github.com/theogg17/Inventory-Intelligence.git
cd Inventory-Intelligence
export REVISION=$(git rev-parse HEAD)
docker compose up --build -d --wait api
curl -fsS http://127.0.0.1:8000/salud
```

En PowerShell la asignación equivalente es `$env:REVISION = git rev-parse HEAD`. Abrí [la interfaz de la API](http://127.0.0.1:8000/docs) para ver los campos y enviar solicitudes. Sin REVISION la versión se registra como local. La API mantiene una base SQLite en el volumen estado. No requiere cuenta de nube ni GPU. La referencia de ejecución es Linux x86-64 con Python 3.12. La compatibilidad con otros procesadores depende de las imágenes y bibliotecas disponibles.

## Ensayar sin contaminar las métricas del local

En una instalación de prueba, estos comandos crean dos pronósticos de ejemplo, registran ventas y verifican que los datos persisten al recrear el contenedor. Para aislar el ensayo de una instancia existente, usá otra máquina o detené la API anterior y usá un nombre de proyecto Compose diferente con la variable COMPOSE_PROJECT_NAME.

```bash
docker compose exec -T api python verificacion.py
docker compose up -d --force-recreate --wait api
curl -fsS http://127.0.0.1:8000/metricas
```

En el primer ejemplo se sugieren 68 panes y se venden 65 sin quiebre. El costo hipotético de los tres sobrantes es $30. El segundo día hubo quiebre, así que solo se cuenta como censurado.

## Rutina del supermercado

1. Al cierre, enviar a `POST /pronosticos` una serie como cordon_flauta, la fecha objetivo AAAA-MM-DD, 98 cantidades enteras consecutivas en orden de más antigua a más reciente y los costos falta y sobra. El sistema de caja debe validar las fechas del historial y tratar las ventas censuradas antes del envío. La API recibe una lista sin fechas individuales.
2. Guardar el identificador devuelto junto a la sugerencia. Hay una sola recomendación por serie y fecha. Un duplicado devuelve 409.
3. Al cierre siguiente, enviar a `POST /pronosticos/{id}/resultado` los campos ventas y hubo_quiebre. Los resultados son de una sola escritura. Las ventas con quiebre no se toman como demanda completa.
4. Consultar `GET /metricas` por serie, versión y modelo. Revisar pendientes, censura, MAE, sesgo y costo medio simulado. El costo supone que se hubiera producido lo sugerido. No mide el gasto real ni se conoce aquí la producción que eligió el encargado.

La retroalimentación se usa para evaluar. El cliente debe aportar el historial actualizado cada día. No hay reentrenamiento ni reemplazo automático. Si crece la censura, revisar disponibilidad antes de interpretar un MAE bajo.

## Repetir M8 fuera de la API

```bash
docker compose build estudio
docker compose run --rm -T estudio > corrida-m8.json
```

El primer uso descarga unos 115 MB de Parquet y verifica SHA-256. El volumen datos evita repetir la descarga. Compará la salida con [el informe de referencia](m8.json). La imagen de estudio se construye aparte y tiene dependencias más pesadas. Alternativa con Python 3.12 en un entorno virtual limpio.

```bash
python -m pip install -r requirements-m8.txt
python -m unittest -v test_inventario estudios.pruebas_fresh estudios.pruebas_m8
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 python -m estudios.m8 > corrida-m8.json
```

## VPS privada, mantenimiento y vuelta atrás

En una VPS Linux con Docker y Compose, repetir los pasos de la API. Restringir SSH a las direcciones autorizadas y mantener cerrado el puerto 8000 al exterior. El servicio carece de autenticación y está publicado solo en la interfaz local. Desde tu computadora, abrir un túnel sustituyendo usuario y servidor.

```bash
ssh -N -L 8000:127.0.0.1:8000 usuario@servidor
```

En otra terminal local consultar salud y métricas. Para compartirlo con terceros hacen falta autenticación, autorización y HTTPS. No exponer directamente esta API de prueba.

Antes de actualizar, anotar la revisión y copiar la base con la API detenida. Mantener una copia privada fuera del servidor.

```bash
git rev-parse HEAD
docker compose stop api
docker compose cp api:/estado/inventario.sqlite3 ./respaldo.sqlite3
docker compose start api
docker compose logs --tail 50 api
```

Para volver a una revisión compatible, ejecutar `git switch --detach SHA_ANTERIOR`, volver a definir REVISION y repetir el comando de construcción de la API. Si cambia el esquema, probar la restauración en un volumen separado antes de cambiar de versión. El apagado normal con `docker compose down` conserva los volúmenes. Evitar la opción de borrado de volúmenes. SQLite está planteado para un único servidor y carga baja.

[Documentación de Compose](https://docs.docker.com/compose/) · [Puertos publicados](https://docs.docker.com/engine/network/port-publishing/) · [Amazon Lightsail](https://aws.amazon.com/lightsail/)
