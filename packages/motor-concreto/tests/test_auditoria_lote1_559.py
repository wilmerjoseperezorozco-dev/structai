"""#559 lote 1: hallazgos de Codex confirmados ejecutando (C: entradas no finitas, G: nombre que se lee como autorización)."""
import math
import os
import sys
import warnings

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.excavacion_estabilidad import SueloExc, angulo_maximo_con_fs, angulo_maximo_seguro
from src.tablestaca import CasoPantalla, Estrato
from src.tablestaca_fondo import falla_fondo, hincado_requerido, nc_skempton, sifonamiento

NAN, INF = math.nan, math.inf


@pytest.mark.parametrize("args", [(NAN, 50.0, 5.0), (100.0, NAN, 5.0), (100.0, 50.0, INF), (100.0, 50.0, 5.0, NAN)])
def test_falla_fondo_rechaza_no_finitos(args):
    with pytest.raises(ValueError, match="no finitos"):
        falla_fondo(*args)


def test_falla_fondo_estado_invalido_es_error_claro():
    with pytest.raises(ValueError, match="no reconocido"):
        falla_fondo(100.0, 50.0, 5.0, estado="otro")


@pytest.mark.parametrize("f", [lambda: sifonamiento(NAN, 2.0, 19.5), lambda: sifonamiento(3.0, INF, 19.5),
                               lambda: sifonamiento(3.0, 2.0, 19.5, recorrido_retenido_m=NAN),
                               lambda: hincado_requerido(NAN, 19.5, 1.5), lambda: nc_skempton(NAN, 5.0)])
def test_flujo_y_nc_rechazan_no_finitos(f):
    with pytest.raises(ValueError):
        f()


@pytest.mark.parametrize("f", [lambda: Estrato(30.0, 18.0, NAN, 30.0), lambda: Estrato(INF, 18.0, 0.0, 30.0),
                               lambda: Estrato(30.0, 18.0, 0.0, 30.0, NAN),
                               lambda: CasoPantalla((Estrato(30.0, 18.0, 0.0, 30.0),), NAN),
                               lambda: CasoPantalla((Estrato(30.0, 18.0, 0.0, 30.0),), 4.0, 0.0, INF)])
def test_pantalla_rechaza_no_finitos(f):
    with pytest.raises(ValueError):
        f()


def test_nombre_obsoleto_avisa_y_da_lo_mismo():
    s = SueloExc(gamma=18.0, c_kpa=10.0, phi_deg=30.0)
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        viejo = angulo_maximo_seguro(4.0, s, 1.25)
    assert any(issubclass(x.category, DeprecationWarning) for x in w)
    assert viejo == angulo_maximo_con_fs(4.0, s, 1.25)
