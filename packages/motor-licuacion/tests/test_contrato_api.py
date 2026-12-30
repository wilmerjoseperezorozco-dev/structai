"""Contrato ResultadoMotor de motor-licuacion (SPT). Perfil de referencia calculado a mano:
0–10 m, γ=18 sobre el nivel freático (2 m), γsat=20, (N1)60=15, FC=3 %, amax=0,3 g, Mw=7,5.
Punto de evaluación = centro de la parte saturada (z=6 m): σv=116, σ'v=76,76, rd=0,9541, CSR=0,2811587, CRR=0,1600576, FS=0,5690730."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "contrato-motor"))

import math

import pytest
from pydantic import ValidationError

from src.contrato_api import AbstencionLicuacion, EstratoSPT, SolicitudLicuacionSPT, licuacion_spt_contrato


def _estrato(**kw):
    base = dict(z_top_m=0.0, z_base_m=10.0, gamma_kn_m3=18.0, gamma_sat_kn_m3=20.0, n1_60=15.0, finos_pct=3.0, no_plastico=True)
    base.update(kw)
    return EstratoSPT(**base)


def _sol(**kw):
    base = dict(amax_g=0.3, mw=7.5, nivel_freatico_m=2.0, estratos=[_estrato()], metodo="v1_nceer")  # valores a mano de la v1
    base.update(kw)
    return SolicitudLicuacionSPT(**base)


def test_primera_subcapa_coincide_con_el_calculo_a_mano():
    # subcapa 2–3 m (centro 2,5 m): σv = 18·2 + 20·0,5 = 46 · σ'v = 46 − 9,81·0,5 · rd = 1 − 0,00765·2,5
    r = licuacion_spt_contrato(_sol())
    e = r.valor["estratos"][0]
    c = e["subcapas"][0]
    sv, sve, rd = 46.0, 46.0 - 9.81 * 0.5, 1.0 - 0.00765 * 2.5
    csr = 0.65 * 0.3 * sv / sve * rd
    crr = 1 / 19 + 15 / 135 + 50 / 195 ** 2 - 1 / 200
    assert c["z_evaluacion_m"] == pytest.approx(2.5) and c["sigma_v_kpa"] == pytest.approx(sv)
    assert c["sigma_v_efectivo_kpa"] == pytest.approx(sve) and c["csr"] == pytest.approx(csr, rel=1e-12)
    assert c["crr"] == pytest.approx(crr, rel=1e-12) and c["fs"] == pytest.approx(crr * (10 ** 2.24 / 7.5 ** 2.56) / csr, rel=1e-12)
    assert r.valor["fs_minimo"] == pytest.approx(min(s["fs"] for s in e["subcapas"])) and r.valor["clasificacion_lpi"] == "muy alto"


def test_contrato_completo():
    r = licuacion_spt_contrato(_sol())
    assert r.unidad_si and r.ecuacion and "Youd" in r.referencia_normativa and "NSR-10" in r.referencia_normativa
    assert r.aviso_responsabilidad_profesional and r.supuestos and isinstance(r.en_borde_dominio, bool)
    assert any("SPT" in s for s in r.supuestos) and any("Kσ" in s or "Ksigma" in s for s in r.supuestos)


def test_sin_nivel_freatico_se_abstiene():
    # #330: un LPI de 0 por falta de dato se leería como "no licúa"; sin nivel freático el motor no responde.
    for metodo in ("v1_nceer", "v2_bi2014"):
        with pytest.raises(AbstencionLicuacion, match="nivel freático"):
            licuacion_spt_contrato(_sol(nivel_freatico_m=None, metodo=metodo))


def test_perfil_que_no_llega_al_nivel_freatico_se_abstiene():
    with pytest.raises(AbstencionLicuacion, match="termina a 10 m"):
        licuacion_spt_contrato(_sol(nivel_freatico_m=12.0))


def test_estrato_sobre_el_nivel_freatico_no_se_evalua():
    seco, saturado = _estrato(z_base_m=5.0), _estrato(z_top_m=5.0, z_base_m=10.0)
    r = licuacion_spt_contrato(_sol(nivel_freatico_m=6.0, estratos=[seco, saturado]))
    assert r.valor["estratos"][0]["estado"] == "sobre el nivel freático" and r.valor["estratos"][1]["categoria"] == "evaluado"


def test_finos_plasticos_no_se_evaluan_con_este_metodo():
    r = licuacion_spt_contrato(_sol(estratos=[_estrato(no_plastico=False, finos_pct=60.0)]))
    e = r.valor["estratos"][0]
    assert e["estado"].startswith("fino plástico") and e["fs"] is None and r.valor["lpi"] == 0.0
    assert r.en_borde_dominio is True


def test_n_alto_es_no_licuable_con_fs_infinito_representado_como_none():
    r = licuacion_spt_contrato(_sol(estratos=[_estrato(n1_60=40.0)]))
    e = r.valor["estratos"][0]
    assert e["estado"] == "no licuable ((N1)60cs ≥ 30)" and e["fs"] is None and r.valor["lpi"] == 0.0


def test_dos_estratos_el_lpi_suma_y_el_minimo_es_el_menor_fs():
    r = licuacion_spt_contrato(_sol(estratos=[_estrato(z_base_m=5.0, n1_60=8.0), _estrato(z_top_m=5.0, z_base_m=10.0, n1_60=22.0)]))
    f0, f1 = (e["fs"] for e in r.valor["estratos"])
    assert f0 < f1 and r.valor["fs_minimo"] == pytest.approx(f0)
    assert r.valor["lpi"] > 0


def test_fs_monotono_en_amax_y_en_n():
    f = lambda **k: licuacion_spt_contrato(_sol(**k)).valor["fs_minimo"]
    assert f(amax_g=0.4) < f(amax_g=0.3) < f(amax_g=0.2)
    g = lambda n: licuacion_spt_contrato(_sol(estratos=[_estrato(n1_60=n)])).valor["fs_minimo"]
    assert g(8.0) < g(15.0) < g(22.0)


def test_borde_cuando_el_fs_minimo_esta_cerca_de_uno_o_hay_finos_altos_o_prof_grande():
    base = licuacion_spt_contrato(_sol(estratos=[_estrato(z_base_m=6.0)]))
    assert base.en_borde_dominio is False
    assert licuacion_spt_contrato(_sol(estratos=[_estrato(finos_pct=50.0)])).en_borde_dominio is True
    assert licuacion_spt_contrato(_sol(estratos=[_estrato(z_base_m=40.0)])).en_borde_dominio is True


def test_estratos_deben_ser_contiguos_desde_cero():
    with pytest.raises(ValueError, match="contigu"):
        licuacion_spt_contrato(_sol(estratos=[_estrato(z_top_m=1.0)]))
    with pytest.raises(ValueError, match="contigu"):
        licuacion_spt_contrato(_sol(estratos=[_estrato(z_base_m=4.0), _estrato(z_top_m=5.0, z_base_m=9.0)]))


def test_gamma_sat_debe_superar_al_agua_y_a_gamma():
    with pytest.raises(ValueError, match="saturado"):
        licuacion_spt_contrato(_sol(estratos=[_estrato(gamma_sat_kn_m3=9.0)]))
    with pytest.raises(ValueError, match="saturado"):
        licuacion_spt_contrato(_sol(estratos=[_estrato(gamma_kn_m3=21.0, gamma_sat_kn_m3=20.0)]))


def test_entradas_obligatorias_y_rangos():
    with pytest.raises(ValidationError):
        SolicitudLicuacionSPT(amax_g=0.3, mw=7.5, estratos=[_estrato()])      # nivel freático obligatorio (puede ser null)
    for kw in (dict(amax_g=0.0), dict(amax_g=float("nan")), dict(mw=float("inf"))):
        with pytest.raises(ValidationError):
            _sol(**kw)
    with pytest.raises(ValueError, match="magnitud"):
        licuacion_spt_contrato(_sol(mw=4.0))


def test_declara_los_limites_medidos_en_328():
    """#328: la memoria lleva la sensibilidad medida, en especial el punto débil con finos ≥ 35 %."""
    from src.contrato_api import LIMITES_MEDIDOS_328
    r = licuacion_spt_contrato(_sol())
    assert LIMITES_MEDIDOS_328 in r.supuestos
    assert "56 %" in LIMITES_MEDIDOS_328 and "finos ≥ 35 %" in LIMITES_MEDIDOS_328 and "no validación independiente" in LIMITES_MEDIDOS_328


# ── v2 en la API (#330, aprobada por Wilmer 2026-12-07) ─────────────────────────────────────────────────────────────
def test_v2_es_el_metodo_por_defecto_y_coincide_con_el_calculo_a_mano():
    s = _sol()
    s = SolicitudLicuacionSPT(**{**s.model_dump(), "metodo": "v2_bi2014", "estratos": [e.model_dump() for e in s.estratos]})
    assert SolicitudLicuacionSPT(amax_g=0.3, mw=7.5, nivel_freatico_m=2.0, estratos=[_estrato()]).metodo == "v2_bi2014"
    r = licuacion_spt_contrato(s)
    c = r.valor["estratos"][0]["subcapas"][0]          # subcapa 2–3 m, centro 2,5 m
    sv, sve, rd = 46.0, 46.0 - 9.81 * 0.5, 1.0 - 0.00765 * 2.5
    dn = math.exp(1.63 + 9.7 / 3.01 - (15.7 / 3.01) ** 2)          # ΔN(FC = 3 %) ≈ 2·10⁻⁷
    ncs = 15.0 + dn
    msf = 1.0 + (1.09 + (ncs / 31.5) ** 2 - 1.0) * (8.64 * math.exp(-7.5 / 4.0) - 1.325)
    crr = 1 / (34 - ncs) + ncs / 135 + 50 / (10 * ncs + 45) ** 2 - 1 / 200
    csr = 0.65 * 0.3 * sv / sve * rd
    assert c["k_sigma"] == 1.0                                     # σ'v = 41,1 kPa < Pa: Kσ no premia
    assert c["msf"] == pytest.approx(msf, rel=1e-12) and c["fs"] == pytest.approx(crr * msf / csr, rel=1e-12)
    assert r.valor["metodo"] == "v2_bi2014" and "Boulanger" in r.referencia_normativa


def test_v2_aplica_k_sigma_en_profundidad():
    profundo = _estrato(z_base_m=20.0)
    r = licuacion_spt_contrato(_sol(metodo="v2_bi2014", estratos=[profundo]))
    hondas = [c for c in r.valor["estratos"][0]["subcapas"] if c["sigma_v_efectivo_kpa"] > 101.325]
    assert hondas and all(c["k_sigma"] < 1.0 for c in hondas)
    c = hondas[-1]
    ncs = r.valor["estratos"][0]["n1_60cs"]
    cs = min(1.0 / (18.9 - 2.55 * math.sqrt(ncs)), 0.3)
    assert c["k_sigma"] == pytest.approx(1.0 - cs * math.log(c["sigma_v_efectivo_kpa"] / 101.325), rel=1e-12)


def test_memoria_de_calculo_cumple_el_contrato():
    from contrato_motor.memoria_calculo import MemoriaCalculo
    r = licuacion_spt_contrato(_sol(metodo="v2_bi2014"))
    m = MemoriaCalculo(**r.valor["memoria_calculo"])
    assert m.motor == "motor-licuacion" and m.no_verifica and m.datos_entrada and m.cargas
    v = m.diseno[0].verificaciones
    assert len(v) == len(r.valor["estratos"][0]["subcapas"])
    assert all(x.cumple == (x.capacidad >= x.demanda) for x in v)
    assert m.cumple is False                                       # FS < 1 en el perfil de referencia
    assert m.resultados_analisis["lpi"] == r.valor["lpi"]


def test_advertencias_mw_menor_7_finos_y_perfil_corto():
    r = licuacion_spt_contrato(_sol(metodo="v2_bi2014", mw=6.5, estratos=[_estrato(finos_pct=40.0)]))
    assert any("AB-RVI-330-LIC-V2" in a for a in r.advertencias)
    assert any("64 de 65" in a for a in r.advertencias)
    assert any("cota inferior" in a for a in r.advertencias) and r.en_borde_dominio
    r = licuacion_spt_contrato(_sol(metodo="v2_bi2014", mw=7.5, estratos=[_estrato(z_base_m=20.0)]))
    from src.contrato_api import AVISO_FS_MENOR_1
    assert r.valor["fs_minimo"] < 1.0 and r.advertencias == [AVISO_FS_MENOR_1]      # sin más avisos que el de Chile


@pytest.mark.parametrize("metodo", ["v1_nceer", "v2_bi2014"])
@pytest.mark.parametrize("n1_60, en_banda", [(27.9, False), (28.0, True), (29.99, True), (30.0, True), (31.99, True), (32.1, False)])
def test_banda_ncs_28_32_marca_borde_sin_cambiar_el_valor(metodo, n1_60, en_banda):
    # #617 G2: corte (N1)60cs = 30. Con finos 3 % ΔN = 0 en v1 (Idriss-Seed, FC ≤ 5 %) y ≈ 2e-10 en v2 (Boulanger-Idriss 2014),
    # así que (N1)60cs ≈ (N1)60; amax baja para que el FS no quede cerca de 1 por otra razón.
    from src.contrato_api import AVISO_BANDA_NCS, _en_banda_ncs
    sol = _sol(metodo=metodo, amax_g=0.05, estratos=[_estrato(z_base_m=12.0, n1_60=n1_60)])
    r = licuacion_spt_contrato(sol)
    n_cs = r.valor["estratos"][0]["n1_60cs"]
    assert _en_banda_ncs(n_cs) is en_banda
    assert (AVISO_BANDA_NCS in r.advertencias) is en_banda
    if en_banda:
        assert r.en_borde_dominio is True
    # el aviso no altera el valor: misma fila que el cálculo sin banda (estado coherente con el corte de 30)
    assert (r.valor["estratos"][0]["categoria"] == "no_licuable") is (n_cs >= 30.0)


def test_banda_ncs_fuera_no_marca_borde_por_si_sola():
    from src.contrato_api import AVISO_BANDA_NCS
    r = licuacion_spt_contrato(_sol(amax_g=0.05, estratos=[_estrato(z_base_m=12.0, n1_60=40.0)]))
    assert r.en_borde_dominio is False and AVISO_BANDA_NCS not in r.advertencias


# ── #758: la etiqueta no afirma lo que el método no puede concluir ─────────────────────────────────────────────────
@pytest.mark.parametrize("metodo", ["v1_nceer", "v2_bi2014"])
def test_fs_mayor_que_1_no_afirma_que_no_licua(metodo):
    r = licuacion_spt_contrato(_sol(amax_g=0.05, estratos=[_estrato(n1_60=25.0)], metodo=metodo))
    e = r.valor["estratos"][0]
    assert e["categoria"] == "evaluado" and e["fs"] >= 1.0
    assert "no licúa" not in e["estado"]
    assert e["estado"].startswith("criterio no activado") and "no descarta licuación" in e["estado"]


@pytest.mark.parametrize("metodo", ["v1_nceer", "v2_bi2014"])
def test_fs_menor_que_1_no_afirma_que_licuara(metodo):
    r = licuacion_spt_contrato(_sol(metodo=metodo))
    e = r.valor["estratos"][0]
    n = len([c for c in e["subcapas"] if c["categoria"] == "evaluado"])
    assert e["fs"] < 1.0
    assert e["estado"] == f"criterio activado: FS < 1 en {n} de {n} subcapas; no confirma que licúe"


@pytest.mark.parametrize("metodo", ["v1_nceer", "v2_bi2014"])
def test_etiqueta_memoria_y_metricas_no_se_contradicen(metodo):
    r = licuacion_spt_contrato(_sol(amax_g=0.05, estratos=[_estrato(n1_60=25.0)], metodo=metodo))
    e = r.valor["estratos"][0]
    textos = [e["estado"], *r.supuestos, *r.valor["memoria_calculo"]["advertencias"]]
    assert not any(t in x.lower() for x in textos for t in ("no licúa", "no ocurre", "sitio seguro"))
    verif = [v for el in r.valor["memoria_calculo"]["diseno"] for v in el["verificaciones"]]
    assert all(v["cumple"] == (v["capacidad"] >= v["demanda"]) for v in verif)
    if metodo == "v2_bi2014":
        assert any("no lo descarta" in s for s in r.supuestos)


def test_sin_subcapas_evaluables_no_reutiliza_la_etiqueta_del_caso_evaluado():
    r = licuacion_spt_contrato(_sol(estratos=[_estrato(z_top_m=0.0, z_base_m=1.0), _estrato(z_top_m=1.0, z_base_m=10.0, no_plastico=False)]))
    for e in r.valor["estratos"]:
        assert not e["estado"].startswith(("criterio activado", "criterio no activado")) and e["categoria"] != "evaluado"


# ── Chile (RESULTADOS_LICUACION_CHILE.md): qué se puede y qué no se puede concluir ─────────────────────────────────
def test_fs_menor_que_1_pide_estudio_y_no_deja_descartar_con_el_lpi():
    from src.contrato_api import AVISO_FS_MENOR_1
    r = licuacion_spt_contrato(_sol(metodo="v2_bi2014"))
    assert r.valor["fs_minimo"] < 1.0 and AVISO_FS_MENOR_1 in r.advertencias
    assert AVISO_FS_MENOR_1 in r.valor["memoria_calculo"]["advertencias"]
    notas = [v["nota"] for el in r.valor["memoria_calculo"]["diseno"] for v in el["verificaciones"] if not v["cumple"]]
    assert notas and all(n.startswith("FS < 1 no confirma") for n in notas)


def test_fs_mayor_que_1_no_lleva_la_alerta_y_su_nota_no_descarta():
    from src.contrato_api import AVISO_FS_MENOR_1
    r = licuacion_spt_contrato(_sol(amax_g=0.05, estratos=[_estrato(n1_60=25.0)], metodo="v2_bi2014"))
    assert r.valor["fs_minimo"] >= 1.0 and AVISO_FS_MENOR_1 not in r.advertencias
    notas = [v["nota"] for el in r.valor["memoria_calculo"]["diseno"] for v in el["verificaciones"]]
    assert notas and all(n.startswith("FS ≥ 1 no descarta") for n in notas)


def test_las_cifras_del_aviso_son_las_medidas_en_chile():
    import json
    from pathlib import Path
    from src.contrato_api import AVISO_FS_MENOR_1, MEDIDO_CHILE
    p = json.loads((Path(__file__).resolve().parents[1] / "validacion" / "chile_resultados.json").read_text(encoding="utf-8"))["principal"]
    si, no, det, rec = p["licuaron"], p["no_licuaron"], p["detectados_fs"], p["reconocidos_fs"]
    assert f"detectó {det} de {si} sitios" in MEDIDO_CHILE and f"solo {rec} de {no} sin" in MEDIDO_CHILE
    assert f"{det + no - rec} de {si + no}" in MEDIDO_CHILE and f"{p['auc_lpi']:.2f}".replace(".", ",") in MEDIDO_CHILE
    assert f"{rec} de {no} sitios en Chile" in AVISO_FS_MENOR_1
    assert MEDIDO_CHILE in licuacion_spt_contrato(_sol(metodo="v2_bi2014")).supuestos
    assert MEDIDO_CHILE not in licuacion_spt_contrato(_sol(metodo="v1_nceer")).supuestos
