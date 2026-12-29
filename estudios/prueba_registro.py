"""Prueba aislada del ciclo completo, sin descargar datos de terceros."""
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import numpy as np

from estudios.m9 import ejecutar
from estudios.registro import configurar, registrar, restaurar


def probar():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["LABORATORIO"] = tmp
        ruta = Path(tmp)/"corrida"
        x = np.random.default_rng(17).random((8, 97))
        with patch("estudios.m9.muestra", return_value=(x, x > 0.2)):
            ejecutar(ruta, 10)
        registrar(ruta)
        cliente = configurar()
        for alias in ("original", "candidato"):
            assert cliente.get_model_version_by_alias("FreshRetail-8", alias).version
        registrar(ruta)
        assert str(cliente.get_model_version_by_alias("FreshRetail-8", "original").version) == "3"
        restaurar(8, "original", 1)
        assert str(cliente.get_model_version_by_alias("FreshRetail-8", "original").version) == "1"
        try:
            restaurar(8, "candidato", 1)
        except ValueError:
            pass
        else:
            raise RuntimeError("Se aceptó un tratamiento incorrecto")
        doc = ruta/"informe.json"
        r = json.loads(doc.read_text())
        r["delta_mae"] = 100
        doc.write_text(json.dumps(r))
        try:
            registrar(ruta)
        except ValueError:
            return
        raise RuntimeError("Se aceptó un informe alterado")


if __name__ == "__main__":
    probar()
