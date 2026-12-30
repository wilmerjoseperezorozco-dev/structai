"""#138: una bomba que trabaja más allá de su caudal de carga nula no permite afirmar que la red cumple."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.contrato_api import SolicitudRed, red_permanente_contrato  # noqa: E402


def _red(h_fuente, h_destino, **kw):
    return SolicitudRed(nodos=[dict(id="A", cota_m=0.0, carga_fija_m=h_fuente), dict(id="B", cota_m=0.0, carga_fija_m=h_destino)],
                        tramos=[dict(id="T", desde="A", hasta="B", longitud_m=1000.0, diametro_m=0.3, c_hw=130.0)],
                        bombas=[dict(id="P", desde="A", hasta="B", h0_m=10.0, a_s2m5=1000.0)], velocidad_max_ms=kw.get("v", 20.0))


def test_bomba_con_carga_negativa_no_da_cumple():
    r = red_permanente_contrato(_red(100.0, 0.0))
    b = r.valor["bombas"]["P"]
    assert b["carga_m"] == pytest.approx(-100.0) and b["caudal_m3s"] == pytest.approx((110 / 1000) ** 0.5, rel=1e-4)
    assert r.valor["cumple"] is None and r.en_borde_dominio and any("carga nula" in a for a in r.advertencias)


def test_un_incumplimiento_sigue_siendo_no_cumple():
    assert red_permanente_contrato(_red(100.0, 0.0, v=0.5)).valor["cumple"] is False


def test_dentro_de_la_curva_no_cambia():
    r = red_permanente_contrato(_red(0.0, 5.0))
    assert r.valor["bombas"]["P"]["carga_m"] == pytest.approx(5.0) and r.valor["cumple"] is True and r.advertencias == []
