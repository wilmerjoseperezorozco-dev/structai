"""K de diseño (teórico, recomendado, nomograma, NSR-10), resistencia F.2.5.3 y torsión de rectángulos macizos."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import (SolicitudCombinada, SolicitudEje, SolicitudPandeo, SolicitudTorsion, combinada_contrato,  # noqa: E402
                 eje_contrato, pandeo_contrato, torsion_contrato)
from src.longitud_efectiva import CASOS, k_nomograma  # noqa: E402
from src.torsion_rectangular import coeficientes, esfuerzos_en  # noqa: E402

BASE = dict(e_mpa=2e5, fy_mpa=250, area_mm2=2000, inercia_mm4=2e6, longitud_m=3)


def pan(**d):
    return pandeo_contrato(SolicitudPandeo(**{**BASE, **d}))


# ───────────── K ─────────────
def test_k_recomendado_nunca_menor_que_el_teorico():
    for caso, (kt, kr, _) in CASOS.items():
        assert kr >= kt, caso


def test_nomograma_valores_de_referencia():
    """Extremos: G → 0 (empotrado) y G → ∞ (articulado) recuperan los casos ideales; G = 1 da los valores
    conocidos del nomograma (0,774 arriostrado y 1,32 desplazable)."""
    assert k_nomograma(0, 0, False)[0] == pytest.approx(0.5, abs=1e-6)
    assert k_nomograma(0, 1e4, False)[0] == pytest.approx(0.7, abs=2e-3)
    assert k_nomograma(0, 0, True)[0] == pytest.approx(1.0, abs=1e-6)
    assert k_nomograma(0, 1e4, True)[0] == pytest.approx(2.0, abs=2e-3)
    kb, ab = k_nomograma(1, 1, False)
    ks, as_ = k_nomograma(1, 1, True)
    assert kb == pytest.approx(0.7743, abs=1e-4) and ks == pytest.approx(1.3173, abs=1e-4)
    assert abs(ab - kb) / kb < 0.02 and abs(as_ - ks) / ks < 0.02      # Dumonteil: dentro de ~2 %


def test_nomograma_crece_con_g_y_desplazable_mayor_que_uno():
    ks = [k_nomograma(g, g, True)[0] for g in (0.5, 1, 2, 5, 10)]
    kb = [k_nomograma(g, g, False)[0] for g in (0.5, 1, 2, 5, 10)]
    assert ks == sorted(ks) and kb == sorted(kb) and min(ks) > 1 and max(kb) < 1


def test_criterios_de_k_en_el_endpoint():
    assert pan(apoyos="empotrado_empotrado").valor.k == 0.5
    v = pan(apoyos="empotrado_empotrado", criterio_k="recomendado").valor
    assert v.k == 0.65 and v.k_teorico == 0.5 and v.k_recomendado == 0.65
    assert pan(criterio_k="nsr10_arriostrado").valor.k == 1.0
    n = pan(criterio_k="nomograma", g_a=1, g_b=1, desplazable=True).valor
    assert n.k == pytest.approx(1.3173, abs=1e-4) and n.desplazable is True
    r = pan(apoyos="empotrado_empotrado")
    assert any("valores de diseño son mayores" in a and "NSR-10" in a for a in r.advertencias)


def test_validaciones_de_k():
    with pytest.raises(ValidationError):
        SolicitudPandeo(**BASE, criterio_k="nomograma", g_a=1)
    with pytest.raises(ValidationError):
        SolicitudPandeo(**BASE)                                              # teórico sin apoyos
    with pytest.raises(ValidationError):
        SolicitudPandeo(**BASE, criterio_k="nsr10_arriostrado", desplazable=True)


# ───────────── resistencia nominal y de diseño ─────────────
def test_acero_f253_inelastico_y_elastico():
    """r = 31,62; L = 3 m, K = 1: KL/r = 94,9 ≤ 4,71√(E/Fy) = 133,2 → Fcr = 0,658^(Fy/Fe)·Fy."""
    v = pan(criterio_k="nsr10_arriostrado", material_columna="acero", p_kn=300).valor
    lam = 3000 / math.sqrt(1000)
    fe = math.pi ** 2 * 2e5 / lam ** 2
    a = v.resistencia_acero
    assert a.ecuacion == "F.2.5.3-2" and a.fcr_mpa == pytest.approx(0.658 ** (250 / fe) * 250)
    assert a.pn_kn == pytest.approx(a.fcr_mpa * 2000 / 1e3) and a.phi_pn_kn == pytest.approx(0.9 * a.pn_kn)
    assert a.cumple is None and a.alcance == "solo_pandeo_por_flexion"       # sin sección declarada: sin veredicto (#1259)
    assert a.fcr_mpa < v.esfuerzo_critico_mpa                  # la curva de diseño queda bajo Johnson/Euler
    e = pan(longitud_m=6, criterio_k="nsr10_arriostrado", material_columna="acero").valor.resistencia_acero
    assert e.ecuacion == "F.2.5.3-3" and e.fcr_mpa == pytest.approx(0.877 * e.fe_mpa)
    curva = pan(criterio_k="nsr10_arriostrado", material_columna="acero").valor.curva_columna
    assert curva[0].fcr_mpa == 250 and [c.fcr_mpa for c in curva] == sorted([c.fcr_mpa for c in curva], reverse=True)


def test_concreto_c1010():
    """Arriostrado con curvatura doble M1/M2 = −0,5: límite 34 + 6 = 40; desplazable: 22 y K ≥ 1."""
    v = pan(criterio_k="nsr10_arriostrado", material_columna="concreto", m1_m2=-0.5).valor.esbeltez_concreto
    assert v.limite == 40 and v.puede_ignorar_esbeltez is False
    d = pan(criterio_k="nomograma", g_a=0, g_b=0, desplazable=True, material_columna="concreto").valor
    assert d.k >= 1.0 and d.esbeltez_concreto.limite == 22
    with pytest.raises(ValueError, match="no se desplaza"):          # #1239: dos datos que se contradicen
        pan(apoyos="empotrado_empotrado", desplazable=True, material_columna="concreto")


# ───────────── alcance de F.2.5.3 (#1259) y concreto solo C.10.10.1 (#1260) ─────────────
TUBO = dict(criterio_k="nsr10_arriostrado", material_columna="acero", seccion_acero="tubular_rectangular",
            elementos_esbeltos=False)


def test_tubular_sin_esbeltos_da_veredicto_solo_con_pu():
    """Tabla F.2.5.1-1: el tubo rectangular sin elementos esbeltos solo tiene PF (F.2.5.3). KL/r = 3000/√1000 = 94,87,
    Fe = π²·2e5/94,87² = 219,3 MPa, Fcr = 0,658^(250/219,3)·250 = 155,2 MPa, φcPn = 0,9·155,2·2000/1000 = 279,3 kN."""
    a = pan(**TUBO, p_kn=250, p_es_mayorada=True).valor.resistencia_acero
    assert a.alcance == "resistencia_de_diseno" and a.estados_limite_sin_verificar == []
    assert a.phi_pn_kn == pytest.approx(279.26, abs=0.01) and a.cumple is True
    assert pan(**TUBO, p_kn=300, p_es_mayorada=True).valor.resistencia_acero.cumple is False
    n = pan(**TUBO, p_kn=250).valor.resistencia_acero                          # carga no declarada mayorada
    assert n.cumple is None and "mayorada" in n.motivo_sin_veredicto


@pytest.mark.parametrize("cambio,falta", [({"seccion_acero": "i_doble_simetria"}, "PT"),
                                          ({"seccion_acero": "canal"}, "PFT"),
                                          ({"seccion_acero": "angulo_sencillo"}, "F.2.5.5"),
                                          ({"elementos_esbeltos": True}, "F.2.5.7"),
                                          ({"elementos_esbeltos": None}, "Tabla F.2.4.1a")])
def test_otras_secciones_quedan_como_solo_pandeo_por_flexion(cambio, falta):
    r = pan(**{**TUBO, **cambio}, p_kn=100, p_es_mayorada=True)
    a = r.valor.resistencia_acero
    assert a.alcance == "solo_pandeo_por_flexion" and a.cumple is None
    assert any(falta in e for e in a.estados_limite_sin_verificar)
    assert any("solo el pandeo por flexión" in x for x in r.advertencias)


def test_concreto_solo_tamiz_c1010_sin_euler_ni_fy():
    """kℓu/r = 1,0·3000/31,62 = 94,87 > 40: hay que considerar esbeltez. No hay Pcr, régimen ni FS en concreto."""
    v = pan(criterio_k="nsr10_arriostrado", material_columna="concreto", fy_mpa=None, m1_m2=-0.5).valor
    assert v.esbeltez == pytest.approx(3000 / math.sqrt(1000)) and v.esbeltez_concreto.puede_ignorar_esbeltez is False
    assert v.carga_critica_kn is None and v.regimen is None and v.factor_seguridad is None
    with pytest.raises(ValidationError):
        SolicitudPandeo(**{**BASE, "criterio_k": "nsr10_arriostrado", "material_columna": "concreto", "p_kn": 100})
    with pytest.raises(ValidationError):
        SolicitudPandeo(**{**BASE, "criterio_k": "nsr10_arriostrado", "fy_mpa": None})          # genérico sin fy
    with pytest.raises(ValidationError):
        SolicitudPandeo(**{**BASE, "criterio_k": "nsr10_arriostrado", "seccion_acero": "tubular_circular"})


# ───────────── torsión rectangular ─────────────
@pytest.mark.parametrize("r,alfa,beta", [(1, 0.208, 0.141), (1.5, 0.231, 0.196), (2, 0.246, 0.229), (3, 0.267, 0.263),
                                         (4, 0.282, 0.281), (6, 0.299, 0.299), (10, 0.312, 0.312)])
def test_coeficientes_st_venant_contra_la_tabla_clasica(r, alfa, beta):
    b, a, _ = coeficientes(r, 1)
    assert a == pytest.approx(alfa, abs=1.5e-3) and b == pytest.approx(beta, abs=1.5e-3)


def test_limite_platina_delgada_y_campo_de_esfuerzos():
    b, a, _ = coeficientes(1000, 1)
    assert b == pytest.approx(1 / 3, rel=1e-3) and a == pytest.approx(1 / 3, rel=1e-3)
    T = 1e6
    _, al, _ = coeficientes(100, 50)
    assert math.hypot(*esfuerzos_en(0, 25, 100, 50, T)) == pytest.approx(T / (al * 100 * 50 ** 2), rel=1e-3)
    assert math.hypot(*esfuerzos_en(50, 25, 100, 50, T)) == pytest.approx(0, abs=1e-6)      # esquina
    assert math.hypot(*esfuerzos_en(50, 0, 100, 50, T)) / (T / (al * 100 * 50 ** 2)) == pytest.approx(0.795, abs=2e-3)
    # girar la sección 90° no cambia el máximo
    assert math.hypot(*esfuerzos_en(25, 0, 50, 100, T)) == pytest.approx(math.hypot(*esfuerzos_en(0, 25, 100, 50, T)))


def test_endpoint_torsion_rectangular_y_eficiencia_material():
    v = torsion_contrato(SolicitudTorsion(seccion=dict(tipo="rectangular_maciza", b_mm=100, h_mm=100), t_knm=1,
                                          g_mpa=8e4, longitud_m=1, densidad_kg_m3=7850)).valor
    assert v.j_mm4 == pytest.approx(0.1406 * 100 ** 4, rel=1e-3) and v.tau_max_mpa == pytest.approx(1e6 / (0.208 * 1e6), rel=2e-3)
    assert v.masa_kg_m == pytest.approx(78.5) and v.eficiencia_relativa_circulo == pytest.approx(0.883, abs=2e-3)
    c = torsion_contrato(SolicitudTorsion(seccion=dict(tipo="circular_maciza", d_mm=100), t_knm=1, g_mpa=8e4,
                                          longitud_m=1)).valor
    assert c.eficiencia_relativa_circulo == pytest.approx(1)
    p = torsion_contrato(SolicitudTorsion(seccion=dict(tipo="rectangular_maciza", b_mm=200, h_mm=20), t_knm=0.1,
                                          g_mpa=8e4, longitud_m=1)).valor
    assert p.eficiencia_relativa_circulo < 0.25


def test_combinada_y_eje_con_rectangulo():
    v = combinada_contrato(SolicitudCombinada(seccion=dict(tipo="rectangular_maciza", b_mm=100, h_mm=50), x_mm=0,
                                              y_mm=25, n_kn=0, mx_knm=0, my_knm=0, t_knm=1, vx_kn=0, vy_kn=0)).valor
    _, al, _ = coeficientes(100, 50)
    assert v.tau_torsion_mpa == pytest.approx(1e6 / (al * 100 * 50 ** 2), rel=1e-3) and v.tau_zx_mpa < 0
    e = eje_contrato(SolicitudEje(tramos=[dict(seccion=dict(tipo="rectangular_maciza", b_mm=100, h_mm=50),
                                               longitud_m=1, g_mpa=8e4)], pares=[dict(nudo=1, t_knm=1)],
                                  apoyos="empotrado_libre")).valor
    assert e.tramos[0].tau_max_mpa == pytest.approx(1e6 / (al * 100 * 50 ** 2))
