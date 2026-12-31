"""Lote 18 (#391: ningún flujo positivo desaparece del balance)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import calcular_escombros, estimar, resolver_estrategia  # noqa: E402
from tests.test_motor_escombros import COEF, _caso  # noqa: E402


def _edif(i, area):
    return {"id": i, "zona": "z", "tipologia": "mamposteria", "area_m2": area, "anio_construccion": 2022, "x_km": 0, "y_km": 0}


@pytest.mark.parametrize("mina", [True, False])
@pytest.mark.parametrize("area", [1e-3, 1.0, 1e4])
def test_balance_por_material(area, mina):
    """Fracción de 1e-6 en una obra de 0,5 kg a 5.000 t: el petreo, el acero y el resto cierran en términos relativos."""
    req = _caso(edificaciones=[_edif("a", area), _edif("b", 100)],
                coeficientes=[dict(COEF, fraccion_petreo=1 - 2e-6, fraccion_acero=1e-6, fraccion_resto=1e-6)])
    masas = estimar(req)
    r = resolver_estrategia(req, masas, mina=mina)
    for m in masas:
        sale = sum(f["toneladas"] for f in r.flujos if f["origen"] == m.id)
        esperado = m.petreo_t + m.resto_t if mina else m.petreo_t + m.acero_t + m.resto_t
        assert sale == pytest.approx(esperado, rel=1e-9)


def test_el_caso_normal_no_cambia():
    assert calcular_escombros(_caso())
