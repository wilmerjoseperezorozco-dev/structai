"""#1588: el edificio publicado de FEMA 451 (cap. 6) sigue reproduciéndose. Reglas: docs/validacion_edificio/."""
import importlib.util
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

RAIZ = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("edificio_fema451", RAIZ / "scripts" / "validacion" / "edificio_fema451.py")
fema = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fema)

# Las etapas que no pasaron, con su explicación en RESULTADOS_EDIFICIO_FEMA451.md. No se quitan ni se amplía su tolerancia.
NO_PASAN = {"s por Ash (in)", "deriva N-S piso 10 (in)"}


def test_etapas_sin_marco():
    malas = {f["que"] for f in fema.comparar(marcos=False)["filas"] if not f["pasa"]}
    assert {m for m in malas if "sin declarar" not in m} == NO_PASAN - {"deriva N-S piso 10 (in)"}
    assert sum("sin declarar" in m for m in malas) == 4              # a 45° la viga principal queda subcargada


def test_periodo_del_marco_publicado():
    t, der = fema.respuesta_ns(fema.ec_liviano(115), 1.0)
    assert t == pytest.approx(1.78, rel=0.05)
    assert der[0] == max(der) and der[-1] == min(der)


def test_resultados_versionados_son_los_del_motor():
    r = json.loads((RAIZ / "docs" / "validacion_edificio" / "resultados_fema451.json").read_text(encoding="utf-8"))
    guardadas = {f["que"]: f["motor"] for f in r["filas"]}
    assert {f["que"] for f in r["filas"] if not f["pasa"] and "sin declarar" not in f["que"]} == NO_PASAN
    for f in fema.comparar(marcos=False)["filas"]:
        assert guardadas[f["que"]] == pytest.approx(f["motor"], rel=1e-4)
