"""#966: ks ≤ 0 ya no apaga el asentamiento en silencio; y con ks dado la zapata SÍ verifica q_neta/ks (antes no lo usaba)."""
import pytest
from pydantic import ValidationError

from src.contrato_api import SolicitudZapata, disenar_zapata_contrato
from src.zapata import Suelo

BASE = dict(c1_mm=400, c2_mm=400, P_serv=800, P_u=1100, Mx_serv=0, My_serv=0, Mx_u=0, My_u=0, q_adm_kpa=200,
            profundidad_desplante_m=1.5, peso_unitario_relleno_kn_m3=17.0, asentamiento_max_mm=25.0, fc_mpa=21.0,
            fy_mpa=420.0)


def _verif_asent(r):
    return [v for v in r.valor["verificaciones"] if v["norma"].startswith("H.4.9")]


@pytest.mark.parametrize("ks", [0.0, -5000.0])
def test_ks_no_positivo_da_422_en_el_contrato(ks):
    with pytest.raises(ValidationError):
        SolicitudZapata(**BASE, ks_kn_m3=ks)


@pytest.mark.parametrize("ks", [0.0, -1.0, float("nan"), float("inf"), True])
def test_ks_no_positivo_falla_en_el_nucleo(ks):
    with pytest.raises(ValueError, match="ks_kn_m3"):
        Suelo(q_adm_kpa=200.0, ks_kn_m3=ks)


def test_sin_ks_se_declara_no_verificado_y_no_hay_verificacion():
    r = disenar_zapata_contrato(SolicitudZapata(**BASE, ks_kn_m3=None))
    assert _verif_asent(r) == [] and any("Asentamiento NO verificado" in x for x in r.supuestos)


def test_con_ks_se_verifica_y_se_comprueba_a_mano():
    r = disenar_zapata_contrato(SolicitudZapata(**BASE, ks_kn_m3=40000.0))
    v = _verif_asent(r)
    assert len(v) == 1 and v[0]["capacidad"] == 25.0
    w_mano = (r.valor["q_max_serv_kpa"] - 17.0 * 1.5) / 40000.0 * 1000      # (kPa − kN/m³·m) / (kN/m³) → m → mm
    assert v[0]["demanda"] == pytest.approx(w_mano) and v[0]["cumple"]
    assert any("balasto (Winkler)" in x for x in r.supuestos)


def test_ks_blando_agranda_la_zapata_hasta_cumplir_el_asentamiento():
    """Antes ks = 6000 daba la misma zapata que sin ks. Ahora la búsqueda agranda la base."""
    sin = disenar_zapata_contrato(SolicitudZapata(**BASE, ks_kn_m3=None))
    blando = disenar_zapata_contrato(SolicitudZapata(**BASE, ks_kn_m3=6000.0))
    assert blando.valor["Lx_m"] * blando.valor["Ly_m"] > sin.valor["Lx_m"] * sin.valor["Ly_m"]
    assert _verif_asent(blando)[0]["cumple"] and _verif_asent(blando)[0]["demanda"] <= 25.0


def test_ks_imposible_no_da_diseno():
    with pytest.raises(ValueError, match="Ninguna zapata"):
        disenar_zapata_contrato(SolicitudZapata(**BASE, ks_kn_m3=100.0))     # w > 25 mm incluso con la base máxima
