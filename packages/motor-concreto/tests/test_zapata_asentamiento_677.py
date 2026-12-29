"""#677: la zapata no se declara conforme sin estado explícito de asentamientos (NSR-10 H.4.9)."""
import pytest
from pydantic import ValidationError

from src.contrato_api import SolicitudZapata, disenar_zapata_contrato

BASE = dict(c1_mm=400, c2_mm=400, P_serv=800.0, P_u=1100.0, q_adm_kpa=200.0, profundidad_desplante_m=1.5,
            peso_unitario_relleno_kn_m3=18.0, asentamiento_max_mm=25.0, fc_mpa=21.0, fy_mpa=420.0)
GEO = dict(total_mm=40.0, diferencial_mm=12.0, luz_entre_apoyos_m=5.0, giro_rad=0.002, tipo="aislada",
           construccion="porticos_concreto", fuente="Estudio geotécnico de prueba", fecha="2026-11-30")


def _v(r):
    return r.valor


def test_sin_ks_ni_geotecnia_cumple_queda_sin_valor():
    v = _v(disenar_zapata_contrato(SolicitudZapata(**BASE, ks_kn_m3=None)))
    assert v["estado_asentamiento"] == "no_evaluado"
    assert v["cumple"] is None and v["cumple_verificaciones_ejecutadas"] is True
    r = disenar_zapata_contrato(SolicitudZapata(**BASE, ks_kn_m3=None))
    assert any("NO evaluados" in a for a in r.advertencias)


def test_con_ks_es_una_estimacion_declarada():
    v = _v(disenar_zapata_contrato(SolicitudZapata(**BASE, ks_kn_m3=30000.0)))
    assert v["estado_asentamiento"] == "estimado_balasto"
    assert v["cumple"] is v["cumple_verificaciones_ejecutadas"] is True


def test_geotecnia_se_compara_con_h49_a_mano():
    r = disenar_zapata_contrato(SolicitudZapata(**BASE, ks_kn_m3=None, asentamiento_geotecnico=GEO))
    v = _v(r)
    geo = {x["norma"]: x for x in v["verificaciones"] if x["norma"].startswith("H.4.9.")}
    assert geo["H.4.9.2"]["capacidad"] == 300.0                          # aislada: 30 cm
    assert geo["H.4.9.3"]["capacidad"] == pytest.approx(5000 / 300)      # pórticos de concreto: L/300
    assert geo["H.4.9.4"]["capacidad"] == pytest.approx(1 / 250)
    assert v["estado_asentamiento"] == "verificado_geotecnico" and v["cumple"] is True
    assert any("Estudio geotécnico de prueba" in s and "2026-11-30" in s for s in r.supuestos)


def test_diferencial_excesivo_no_cumple():
    g = dict(GEO, diferencial_mm=20.0)                                    # 20 > 16,7 mm
    v = _v(disenar_zapata_contrato(SolicitudZapata(**BASE, ks_kn_m3=None, asentamiento_geotecnico=g)))
    assert v["cumple"] is False and v["cumple_verificaciones_ejecutadas"] is False


def test_sin_giro_no_se_finge_verificado():
    g = {k: x for k, x in GEO.items() if k != "giro_rad"}
    r = disenar_zapata_contrato(SolicitudZapata(**BASE, ks_kn_m3=None, asentamiento_geotecnico=g))
    assert "H.4.9.4" not in {x["norma"] for x in r.valor["verificaciones"]}
    assert any("H.4.9.4" in a for a in r.advertencias)


@pytest.mark.parametrize("cambio", [dict(fuente=""), dict(total_mm=-1.0), dict(tipo="otra"), dict(extra=1)])
def test_geotecnia_invalida_es_422(cambio):
    with pytest.raises(ValidationError):
        SolicitudZapata(**BASE, ks_kn_m3=None, asentamiento_geotecnico=dict(GEO, **cambio))
