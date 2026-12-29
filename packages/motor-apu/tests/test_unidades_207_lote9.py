"""Lote 9 de la auditoría (#207): datos puente inválidos, claves inexistentes y unidades SI que no se reconocían."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.unidades import CANONICAS, FaltaDato, convertir, convertir_precio, normalizar  # noqa: E402

NAN, INF = float("nan"), float("inf")


@pytest.mark.parametrize("malo", [-0.1, 0, NAN, INF])
def test_dato_puente_positivo_y_finito(malo):
    casos = [("m2", "m3", "espesor_m"), ("ml", "m2", "ancho_m"), ("m3", "t", "densidad_t_m3"), ("gal", "L", "contenido_L"),
             ("h", "dia", "jornada_h"), ("m2", "un", "piezas_por_m2"), ("ml", "un", "longitud_pieza_m"), ("m3", "m3-km", "distancia_km")]
    for de, a, nombre in casos:
        with pytest.raises(ValueError, match=nombre):
            convertir(1, de, a, **{nombre: malo})
    with pytest.raises(ValueError, match="densidad"):
        convertir_precio(100, "m3", "t", densidad_t_m3=malo)


def test_valor_no_finito_y_clave_inexistente():
    for x in (NAN, INF):
        with pytest.raises(ValueError, match="finito"):
            convertir(x, "m2", "m2")
    with pytest.raises(ValueError, match="no canónica"):
        convertir(5, "inexistente", "inexistente")
    assert convertir(5, "m2", "m2").valor == 5


def test_jornal_y_dia_no_son_lo_mismo():
    with pytest.raises(FaltaDato, match="personas"):
        convertir(1, "jornal", "dia")


@pytest.mark.parametrize("clave", [k for k in CANONICAS if k != "gl"])       # "gl" necesita contexto: global o galón
def test_toda_unidad_canonica_se_reconoce(clave):
    assert normalizar(clave).unidad == clave
    if clave != "gn":                                                        # su símbolo, "g", es el del gramo
        assert normalizar(CANONICAS[clave][0]).unidad == clave


def test_mili_no_se_confunde_con_mega():
    assert normalizar("mPa").ambigua and normalizar("mPa").unidad is None
    assert normalizar("MPa").unidad == normalizar("mpa").unidad == "MPa"
