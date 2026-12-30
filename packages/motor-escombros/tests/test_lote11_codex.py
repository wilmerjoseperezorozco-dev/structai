"""Lote 11 de la auditoría (#391): ninguna masa desaparece del balance y un caso sin nada que asignar no revienta."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import calcular_escombros, estimar, resolver_estrategia  # noqa: E402
from tests.test_motor_escombros import COEF, _caso  # noqa: E402


def _edif(i, area):
    return {"id": i, "zona": "z", "tipologia": "mamposteria", "area_m2": area, "anio_construccion": 2022, "x_km": 0, "y_km": 0}


@pytest.mark.parametrize("areas", [(1e-7,), (1e-7, 100)])
def test_masa_diminuta_se_rechaza_en_vez_de_perderse(areas):
    with pytest.raises(ValueError, match="de escombro"):
        calcular_escombros(_caso(edificaciones=[_edif(f"e{k}", a) for k, a in enumerate(areas)]))


def test_masa_pequena_pero_resoluble_se_conserva():
    req = _caso(edificaciones=[_edif("chica", 0.01), _edif("grande", 100)])          # 5 kg y 50 t
    masas = estimar(req)
    r = resolver_estrategia(req, masas, mina=False)
    assert sum(f["toneladas"] for f in r.flujos if f["origen"] == "chica") == pytest.approx(0.005, abs=1e-6)


def test_solo_acero_y_sin_plantas():
    req = _caso(plantas=[], coeficientes=[dict(COEF, fraccion_petreo=0, fraccion_acero=1, fraccion_resto=0)])
    r = resolver_estrategia(req, estimar(req), mina=True)
    assert r.factible and r.aprovechamiento == pytest.approx(1.0) and not r.flujos
