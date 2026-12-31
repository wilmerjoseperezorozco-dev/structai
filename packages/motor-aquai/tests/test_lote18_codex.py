"""Lote 18 (#139, #722: diámetro interior mínimo de la Res. 0330 y altitud sin suponer)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import BombeoRequest, ManningRequest, MaterialTuberia, calcular_bombeo, calcular_manning  # noqa: E402
from src.verificador_res0330 import verificar_diametro_minimo  # noqa: E402
from tests.test_hidraulica_lote_e import BO  # noqa: E402


def _m(tipo, **k):
    return calcular_manning(ManningRequest(caudal_diseno_ls=2, pendiente_m_m=0.01, material=MaterialTuberia.PVC, tipo_sistema=tipo, **k))


@pytest.mark.parametrize("tipo,minimo", [("sanitario", 170), ("pluvial", 260), ("combinado", 260)])
def test_la_seleccion_respeta_el_minimo(tipo, minimo):
    libre, r = _m(None), _m(tipo)
    assert libre.diametro_interno_mm < minimo <= r.diametro_interno_mm
    assert any("no se ofrece ese tubo" in a for a in r.advertencias)
    assert [v.estado for v in r.verificaciones_normativas if v.regla.startswith("diametro")] == ["cumple"]


def test_un_diametro_dado_por_el_usuario_se_juzga():
    r = _m("pluvial", diametro_nominal_mm=200)
    assert r.verificaciones_normativas[-1].estado == "no_cumple" and any("Diámetro interior mínimo" in a for a in r.advertencias)


@pytest.mark.parametrize("d,tipo,estado", [(170, "sanitario", "cumple"), (169.9, "sanitario", "requiere_criterio"), (139.9, "sanitario", "no_cumple"),
                                           (260, "combinado", "cumple"), (259.9, "pluvial", "no_cumple"), (500, None, "no_evaluado")])
def test_fronteras(d, tipo, estado):
    assert verificar_diametro_minimo(d, tipo).estado == estado


def test_sin_altitud_no_hay_veredicto_de_cavitacion():
    geo = dict(altura_eje_sobre_agua_min_m=3.0, temperatura_agua_c=25.0, suma_k_succion=3.4, npshr_fabricante_m=1.0)
    sin = {k: v for k, v in BO.items() if k != "altitud_msnm"}
    r = calcular_bombeo(BombeoRequest(**sin, **geo))
    assert r.estado_cavitacion == "no_evaluable" and r.npsh_disponible_m is None and any("altitud_msnm" in a for a in r.advertencias)
    assert calcular_bombeo(BombeoRequest(**sin, **geo, altitud_msnm=0)).estado_cavitacion == "margen_suficiente"
