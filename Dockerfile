FROM python:3.12-slim AS base
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN mkdir /estado && chown 10001:10001 /estado

FROM base AS estudio
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements-fresh.txt requirements-m8.txt ./
RUN pip install --no-cache-dir -r requirements-m8.txt && mkdir /app/datos && chown 10001:10001 /app/datos
COPY estudios estudios
COPY docs/m8.json docs/m8.json
ENV OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
USER 10001:10001
CMD ["python","-m","estudios.m8"]

FROM base AS api
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt
COPY inventario inventario
COPY ejemplos ejemplos
COPY test_inventario.py verificacion.py ./
ARG REVISION=local
ENV BASE=/estado/inventario.sqlite3 REVISION=$REVISION
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=4s --start-period=10s --retries=5 CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/salud',timeout=3)"]
CMD ["uvicorn","inventario.api:app","--host","0.0.0.0","--port","8000"]
