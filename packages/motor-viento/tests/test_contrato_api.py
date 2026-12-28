"""Contrato uniforme de motor-viento (#357): presiones de componentes y revestimientos.

Las cifras se comparan contra el cálculo directo con b6 (ya validado contra FEMA P-55, #292) y contra valores a mano;
las entradas inválidas deben fallar citando la norma, nunca asumir un valor."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "contrato-motor"))

import pytest
from pydantic import ValidationError

from src import b6
from src.contrato_api import SolicitudPresiones, presiones_componentes


def _sol(**kw):
    base = dict(v_m_s=28.0, exposicion="C", altura_media_m=6.0, pendiente_deg=20.0, kzt=1.0, grupo_uso="II",
                cerramiento="cerrado",
                superficies=[dict(tipo="cubierta", zona="3", area_efectiva_m2=2.0),
                             dict(tipo="muro", zona="5", area_efectiva_m2=5.0),
                             dict(tipo="alero", zona="2", area_efectiva_m2=1.5)])
    base.update(kw)
    return SolicitudPresiones(**base)


def test_qh_a_mano():
    r = presiones_componentes(_sol())["qh"]
    kz = 2.01 * (6.0 / 274.3) ** (2 / 9.5)                 # Tabla B.6.5-2, exposición C
    assert r.valor == pytest.approx(0.613 * kz * 1.0 * 0.85 * 28.0 ** 2 * 1.0, rel=1e-3)
    assert r.unidad_si == "Pa" and "Ley 400" in r.aviso_responsabilidad_profesional


def test_presiones_iguales_al_calculo_validado():
    out = presiones_componentes(_sol())
    qh = out["qh"].valor
    cub = out["superficie_1_cubierta_zona_3"].valor
    _, esperado = b6.presiones_netas(qh, b6.gcp_cubierta("3", 2.0, 20.0, "-"), 0.18)
    assert cub["succion_neta_pa"] == pytest.approx(esperado, abs=0.2)
    assert cub["succion_neta_pa"] < 0 < cub["presion_neta_pa"]
    muro = out["superficie_2_muro_zona_5"].valor
    _, esperado = b6.presiones_netas(qh, b6.gcp_muro("5", 5.0, "-", 20.0), 0.18)
    assert muro["succion_neta_pa"] == pytest.approx(esperado, abs=0.2)


def test_alero_solo_succion_y_errata_declarada():
    r = presiones_componentes(_sol())["superficie_3_alero_zona_2"]
    assert "presion_neta_pa" not in r.valor and r.valor["succion_neta_pa"] < 0


def test_region_del_mapa_equivale_a_su_v():
    a = presiones_componentes(_sol())
    b = presiones_componentes(_sol(v_m_s=None, region=3))      # región 3 = 28 m/s
    assert a["qh"].valor == b["qh"].valor


def test_muro_con_pendiente_baja_reduce_10_por_ciento():
    alto = presiones_componentes(_sol(pendiente_deg=20.0))["superficie_2_muro_zona_5"].valor["gcp_succion"]
    bajo = presiones_componentes(_sol(pendiente_deg=5.0))["superficie_2_muro_zona_5"].valor["gcp_succion"]
    assert bajo == pytest.approx(0.9 * alto, abs=1e-3)


def test_importancia_sube_la_presion():
    ii = presiones_componentes(_sol())["qh"].valor
    iv = presiones_componentes(_sol(grupo_uso="IV"))["qh"].valor
    assert iv == pytest.approx(1.15 * ii, rel=1e-3)


@pytest.mark.parametrize("cambio", [
    dict(region=3),                                            # V y región a la vez
    dict(v_m_s=None),                                          # ni V ni región
    dict(altura_media_m=25.0),                                 # fuera del alcance v1 (h ≤ 18 m)
    dict(kzt=0.8),                                             # Kzt < 1
    dict(pendiente_deg=50.0),                                  # cubiertas a dos aguas: θ ≤ 45°
    dict(superficies=[dict(tipo="muro", zona="2", area_efectiva_m2=1.0)]),
    dict(superficies=[dict(tipo="alero", zona="1", area_efectiva_m2=1.0)]),
    dict(superficies=[]),
    dict(exposicion="A"),
])
def test_entradas_invalidas_fallan(cambio):
    with pytest.raises(ValidationError):
        _sol(**cambio)


def test_l2c01_minimo_de_400_pa_en_componentes_a_mano():
    # L2c-01 (#559), NSR-10 B.6.1.3.2 (pág. 240): presión neta de diseño ≥ 0,40 kN/m² en cualquier dirección normal.
    # A mano: Kz = 2,01·(6/274,3)^(2/9,5) = 0,8989; qh = 0,613·0,8989·0,85·17² = 135,36 Pa.
    # Zona 1, 2 m², θ = 20° (Fig. B.6.5-8C): GCp− = −0,9 + 0,1·log10(2) = −0,8699; GCp+ = 0,5 − 0,2·log10(2) = 0,4398.
    # p− = 135,36·(−0,8699 − 0,18) = −142,1 Pa; p+ = 135,36·(0,4398 + 0,18) = +83,9 Pa → gobierna el mínimo en los dos sentidos.
    out = presiones_componentes(_sol(v_m_s=17.0, superficies=[dict(tipo="cubierta", zona="1", area_efectiva_m2=2.0)]))
    assert out["qh"].valor == pytest.approx(135.36, abs=0.01)
    c = out["superficie_1_cubierta_zona_1"]
    assert c.valor["succion_neta_pa"] == pytest.approx(-142.1, abs=0.05)
    assert c.valor["presion_neta_pa"] == pytest.approx(83.9, abs=0.05)
    assert c.valor["succion_diseno_pa"] == -400.0 and c.valor["presion_diseno_pa"] == 400.0
    assert c.valor["gobierna_minimo_succion"] and c.valor["gobierna_minimo_presion"]
    assert any("B.6.1.3.2" in a for a in c.advertencias)


def test_l2c01_si_la_calculada_supera_el_minimo_no_cambia():
    out = presiones_componentes(_sol(v_m_s=40.0, superficies=[dict(tipo="cubierta", zona="3", area_efectiva_m2=2.0)]))
    c = out["superficie_1_cubierta_zona_3"].valor
    assert c["succion_neta_pa"] < -400 and c["succion_diseno_pa"] == c["succion_neta_pa"]
    assert not c["gobierna_minimo_succion"]


def test_l2c01_alero_sin_gcp_positivo_igual_lleva_400_a_presion():
    c = presiones_componentes(_sol(superficies=[dict(tipo="alero", zona="2", area_efectiva_m2=1.5)]))["superficie_1_alero_zona_2"].valor
    assert c["presion_diseno_pa"] == 400.0 and c["gobierna_minimo_presion"]


def test_l2c03_edificio_abierto_se_rechaza_hasta_implementar_cn():
    with pytest.raises(ValidationError, match="B.6.5.13.3"):
        _sol(cerramiento="abierto")


# --- Regiones 6 y 7 de la Fig. B.6.4-1 (Decreto 1711 de 2021, #189) ---

@pytest.mark.parametrize("region,v", [(6, 44.0), (7, 49.0)])
def test_regiones_del_archipielago_equivalen_a_su_v_b23(region, v):
    # Columna de las combinaciones B.2.3 del decreto (160 y 175 km/h); grupo II: I = 1,00 con o sin huracanes.
    a = presiones_componentes(_sol(v_m_s=v))["qh"].valor
    b = presiones_componentes(_sol(v_m_s=None, region=region))["qh"].valor
    assert a == b


def test_qh_san_andres_a_mano():
    r = presiones_componentes(_sol(v_m_s=None, region=6))["qh"]
    kz = 2.01 * (6.0 / 274.3) ** (2 / 9.5)
    assert r.valor == pytest.approx(0.613 * kz * 1.0 * 0.85 * 44.0 ** 2 * 1.0, rel=1e-3)


def test_importancia_huracan_solo_grupo_i_y_v_mayor_45():
    # Tabla B.6.5-1: con huracanes y V > 45 m/s el grupo I baja de 0,87 a 0,77; los demás grupos no cambian.
    assert b6.importancia("I", 49.0, True) == 0.77
    assert b6.importancia("I", 44.0, True) == 0.87          # V = 40–45 m/s: primera columna
    assert b6.importancia("I", 49.0, False) == 0.87
    assert [b6.importancia(g, 49.0, True) for g in ("II", "III", "IV")] == [1.00, 1.15, 1.15]
    with pytest.raises(ValueError, match="B.6.5-1"):
        b6.importancia("V", 30.0, False)


def test_providencia_grupo_i_usa_077():
    r = presiones_componentes(_sol(v_m_s=None, region=7, grupo_uso="I"))["qh"]
    kz = 2.01 * (6.0 / 274.3) ** (2 / 9.5)
    assert r.valor == pytest.approx(0.613 * kz * 1.0 * 0.85 * 49.0 ** 2 * 0.77, rel=1e-3)
    assert any("I = 0.77" in x for x in r.supuestos)


def test_archipielago_avisa_columna_b24_y_vidrios():
    adv = " ".join(presiones_componentes(_sol(v_m_s=None, region=7))["qh"].advertencias)
    assert "61 m/s" in adv and "B.2.4" in adv and "B.6.5.9.3" in adv
    assert not presiones_componentes(_sol(v_m_s=None, region=5))["qh"].advertencias


def test_region_8_no_existe():
    with pytest.raises(ValidationError):
        _sol(v_m_s=None, region=8)


def test_tablas_del_decreto_consistentes():
    # La columna B.2.4 ≈ V_B.2.3·√1,6 (relación de presiones 1,6) con el redondeo de la tabla del decreto.
    for r, v in b6.V_REGION.items():
        assert b6.V_REGION_B24[r] == pytest.approx(v * 1.6 ** 0.5, abs=1.2)
