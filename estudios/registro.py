"""Registro privado de modelos experimentales y recuperación de alias."""
import argparse
import hashlib
import json
import os
from pathlib import Path

import lightgbm as lgb
import mlflow
import mlflow.lightgbm
import numpy as np
from mlflow import MlflowClient

from estudios.control import diagnostico
from estudios.m9 import TRATOS, resumir


def configurar():
    raiz = Path(os.environ.get("LABORATORIO", "datos/laboratorio")).resolve()
    raiz.mkdir(exist_ok=True, parents=True)
    mlflow.set_tracking_uri(f"sqlite:///{raiz}/registro.db")
    mlflow.set_registry_uri(mlflow.get_tracking_uri())
    cliente = MlflowClient()
    nombre = "Inventario-M9"
    if not cliente.get_experiment_by_name(nombre):
        cliente.create_experiment(nombre, artifact_location=(raiz/"artefactos").as_uri())
    mlflow.set_experiment(nombre)
    return cliente


def nombre_modelo(series):
    return f"FreshRetail-{series}"


def verificar_version(nombre, version):
    modelo = mlflow.lightgbm.load_model(f"models:/{nombre}/{version}")
    if modelo.num_feature() != 17:
        raise ValueError("Se requieren 17 variables de M9")
    return modelo


def registrar(carpeta):
    informe = json.loads((carpeta/"informe.json").read_text(encoding="utf8"))
    with np.load(carpeta/"diarios.npz") as d:
        recalculo = resumir(d["original"], d["reconstruccion"])
    if any(informe[k] != v for k, v in recalculo.items()):
        raise ValueError("Los resultados no coinciden con los agregados diarios")
    control = diagnostico(informe)
    cliente = configurar()
    nombre = nombre_modelo(informe["series"])
    versiones = {}
    with mlflow.start_run(run_name=nombre) as padre:
        mlflow.log_params({k: informe[k] for k in ("series", "semilla", "datos", "inicio", "fin")})
        mlflow.set_tags({"revision": os.getenv("REVISION", "local"), "decision": control["estado"]})
        mlflow.log_metrics(dict(delta_mae=informe["delta_mae"],
                                cambio_cobertura_pp=control["cambio_cobertura_pp"]))
        mlflow.log_dict(control, "decision.json")
        for fuente in ("m9.py", "m8.py", "control.py", "fresh.py"):
            mlflow.log_artifact(str(Path(__file__).with_name(fuente)), "codigo")
        for archivo in ("informe.json", "diarios.npz"):
            mlflow.log_artifact(str(carpeta/archivo))
        for trato, clave, alias in zip(TRATOS, ("original", "reconstruccion"),
                                       ("original", "candidato"), strict=True):
            ruta = carpeta/f"{trato}.txt"
            modelo = lgb.Booster(model_file=str(ruta))
            with mlflow.start_run(run_name=trato, nested=True):
                mlflow.log_params(dict(trato=trato, iteraciones=modelo.current_iteration(),
                                       sha256=hashlib.sha256(ruta.read_bytes()).hexdigest(),
                                       fechas_ajuste="2024-04-11 a 2024-06-25"))
                for i, semana in enumerate(informe["semanas"]):
                    mlflow.log_metric("mae_semanal", semana[clave]["mae"], step=i+1)
                for k in ("mae", "sesgo"):
                    mlflow.log_metric(k+"_seis_semanas", informe[clave][k])
                ejemplo = np.zeros((1, 17), dtype=np.float32)
                info = mlflow.lightgbm.log_model(
                    modelo, name="pronostico", registered_model_name=nombre,
                    signature=mlflow.models.infer_signature(ejemplo, modelo.predict(ejemplo)),
                    pip_requirements=[f"lightgbm=={lgb.__version__}", f"numpy=={np.__version__}"])
                version = info.registered_model_version
                recuperado = verificar_version(nombre, version)
                matriz = np.random.default_rng(17).random((20, 17)).astype("float32")
                np.testing.assert_allclose(modelo.predict(matriz), recuperado.predict(matriz))
                cliente.set_model_version_tag(nombre, version, "tratamiento", clave)
                versiones[alias] = str(version)
        mlflow.log_dict(versiones, "versiones.json")
        for alias, version in versiones.items():
            cliente.set_registered_model_alias(nombre, alias, version)
        print(json.dumps(dict(ejecucion=padre.info.run_id, modelo=nombre, versiones=versiones,
                              control=control), ensure_ascii=False))


def restaurar(series, alias, version):
    cliente = configurar()
    nombre = nombre_modelo(series)
    ficha = cliente.get_model_version(nombre, str(version))
    esperado = {"original": "original", "candidato": "reconstruccion"}[alias]
    if ficha.tags.get("tratamiento") != esperado:
        raise ValueError("Versión incompatible con el tratamiento del alias")
    verificar_version(nombre, version)
    previo = cliente.get_model_version_by_alias(nombre, alias).version
    with mlflow.start_run(run_name="restaurar"):
        mlflow.log_params(dict(modelo=nombre, alias=alias, previo=previo, destino=version))
        cliente.set_registered_model_alias(nombre, alias, str(version))
    print(nombre, alias, previo, "->", version)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    acciones = p.add_subparsers(required=True)
    alta = acciones.add_parser("registrar")
    alta.add_argument("carpeta", type=Path)
    vuelta = acciones.add_parser("restaurar")
    vuelta.add_argument("series", type=int)
    vuelta.add_argument("alias", choices=["original", "candidato"])
    vuelta.add_argument("version", type=int)
    args = p.parse_args()
    if hasattr(args, "carpeta"):
        registrar(args.carpeta)
    else:
        restaurar(args.series, args.alias, args.version)
