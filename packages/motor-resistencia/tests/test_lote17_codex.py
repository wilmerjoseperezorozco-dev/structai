"""Lote 17 (#1239): una columna con momento no se aprueba solo por carga axial, y los apoyos no contradicen el desplazamiento."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import SolicitudPandeo, pandeo_contrato  # noqa: E402

BASE = dict(e_mpa=2e5, fy_mpa=250, area_mm2=2000, inercia_mm4=2e6, longitud_m=3, criterio_k="nsr10_arriostrado", material_columna="acero",
            seccion_acero="tubular_rectangular", elementos_esbeltos=False, p_kn=250, p_es_mayorada=True)


def _r(**k):
    return pandeo_contrato(SolicitudPandeo(**{**BASE, **k})).valor.resistencia_acero


def test_con_momento_no_hay_veredicto_axial():
    assert _r().cumple is True
    r = _r(momento_knm=20, modulo_s_mm3=4e4)
    assert r.cumple is None and "F.2.8.1" in r.motivo_sin_veredicto and r.phi_pn_kn == pytest.approx(_r().phi_pn_kn)


@pytest.mark.parametrize("apoyos,desplazable", [("articulado_articulado", True), ("empotrado_libre", False)])
def test_apoyos_que_contradicen_el_desplazamiento(apoyos, desplazable):
    with pytest.raises(ValueError, match="dice lo contrario"):
        _r(apoyos=apoyos, desplazable=desplazable, criterio_k="teorico")
