"""Casos de la auditoría del 2026-12-28 (#336): verificador, criterios fuera de dominio y arranque del optimizador."""
import dataclasses
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import bombas as b  # noqa: E402
from src import diametros as dm  # noqa: E402
from src import hidraulica as h  # noqa: E402
from src import soportes as sp  # noqa: E402

DEM = h.Demanda(80, 100, 0, 0, fuente="caso")
SUBE = [((0.0, 0.0, 0.0), (0.0, 0.0, 10.0))]
T100 = h.Tuberia("DN100", 0.1, 120)
NAN = float("nan")


def _red(gamma=9.81):
    return h.calcular(SUBE, SUBE[0][0], [SUBE[0][1]], DEM, T100, {}, gamma=gamma)


@pytest.mark.parametrize("gamma", [9.0, 9.5, 9.81])
def test_el_verificador_usa_el_gamma_del_calculo(gamma):
    assert h.verificar(_red(gamma), DEM) == []


def test_el_verificador_detecta_caudales_adulterados():
    r = _red()
    n, p, _ = r.rociadores[0]
    r.tramos[0].q_lpm = 0.0
    falso = dataclasses.replace(r, rociadores=[(n, p, 0.0)], q_rociadores_lpm=0.0, q_total_lpm=0.0, p_alimentacion_kpa=p + 98.1)
    assert any("K·√P" in e for e in h.verificar(falso, DEM))


def test_criterios_imposibles_se_rechazan():
    with pytest.raises(ValueError, match="margen_npsh_m"):
        b.CriteriosBomba((b.CriterioCurva(0.0, None, 1.4),), (0.5, 1.5), (1.0,), -100, (10,), 1.15, 40, 70, fuente="caso")
    with pytest.raises(ValueError, match="masa"):
        sp.CriteriosSoporte(12, 24, 3.6, 0.065, 45, {"DN100": -20}, fuente="caso")
    for v in (NAN, float("inf"), -1):
        with pytest.raises(ValueError):
            dm.Restricciones(v, None, False, fuente="caso")
        with pytest.raises(ValueError):
            dm.Opcion(T100, v)


def test_un_tanque_justo_admite_la_red_estrecha_aunque_la_ancha_no():
    """Con más diámetro los otros rociadores descargan más: la red ancha se pasa del tanque y la estrecha cabe."""
    tramos = [((0.0, 0.0, 0.0), (3.0, 0.0, 0.0)), ((3.0, 0.0, 0.0), (6.0, 0.0, 0.0)), ((3.0, 0.0, 0.0), (3.0, 0.0, 2.0))]
    operan = [(6.0, 0.0, 0.0), (3.0, 0.0, 2.0)]
    cat = [dm.Opcion(h.Tuberia("DN50", 0.05, 120), 100), dm.Opcion(T100, 200)]
    le = {(t, d): 0.0 for t in ("codo90", "te_lateral") for d in ("DN50", "DN100")}
    r = dm.Restricciones(50.0, None, False, fuente="caso")
    tq = lambda v: dm.Tanque(60, 0.0, v, 0.0, 0.0, fuente="caso")  # noqa: E731
    arg = (tramos, (0.0, 0.0, 0.0), operan, DEM, cat, le)
    pb = dm._Problema(*arg, tq(None), r)
    ancha, estrecha = pb.evaluar((1, 1, 1)).volumen_m3, pb.evaluar((0, 0, 0)).volumen_m3
    assert ancha > estrecha
    medio = (ancha + estrecha) / 2
    s = dm.optimizar(*arg, tq(medio), r, iteraciones=50)
    assert s.mejor is not None and s.mejor.costo == dm.exhaustivo(*arg, tq(medio), r).costo
    no = dm.optimizar(*arg, tq(estrecha / 2), r, iteraciones=50)
    assert no.mejor is None and "ninguna de las 8" in no.motivo
