"""#1198, #1199 y #1222: procedencia de la IDF y de K1/K2, y memoria PDF calculada por el servidor. El texto se lee del PDF."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError
from reportlab import rl_config

from src import CaudalesRequest, HidrologiaRequest, SolicitudMemoria, calcular_caudales, calcular_hidrologia
from src.memoria import MODULOS, ModulosMemoria, calcular_modulos
from src.pdf_memoria import _rotulo, _txt, _valor, generar_memoria_pdf

CUENCA = dict(area_cuenca_ha=45, longitud_cauce_m=850, pendiente_media=0.05, periodo_retorno=25,
              coeficiente_escorrentia=0.55)
ILUSTRATIVA = {**CUENCA, "region_idf": "caribe", "acepta_idf_referencial": True}
CURVA = dict(c1=2500, x0=20, c2=0.9, periodo_retorno_anos=25, duracion_min_min=5, duracion_max_min=360,
             estacion="Aeropuerto E. Cortissoz 29045190", periodo_datos="1985-2015", metodo_ajuste="Gumbel",
             fuente="Curvas IDF del prestador, versión 2016")
ESTACION = {**CUENCA, "curva_idf": CURVA}
MODULOS_EJ = dict(
    poblacion=dict(poblacion_censal=10000, anio_censo=2018, anio_diseno=2050, tasa_crecimiento=0.012,
                   nivel_complejidad="medio"),
    caudales=dict(poblacion_diseno=13784, altura_msnm=50),
    hidraulica=dict(caudal_ls=32.5, longitud_m=500, cota_inicio_m=60, material="PVC"),
    hidrologia=ILUSTRATIVA,
    manning=dict(caudal_diseno_ls=18, pendiente_m_m=0.008, material="PVC"),
)


@pytest.fixture()
def texto_pdf(tmp_path, monkeypatch):
    monkeypatch.setattr(rl_config, "pageCompression", 0)

    def f(modulos, **kw):
        ruta = generar_memoria_pdf(SolicitudMemoria(modulos=modulos, **kw), str(tmp_path / "m.pdf"))
        crudo = open(ruta, "rb").read().decode("latin-1")
        trozos = re.findall(r"\(((?:\\.|[^\\()])*)\)\s*Tj", crudo)
        limpio = [re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), t) for t in trozos]
        s = " ".join(re.sub(r"\\(.)", r"\1", t) for t in limpio)
        return re.sub(r"\s+", " ", s.encode("latin-1").decode("cp1252", "replace"))
    return f


# ───────── #1198: procedencia de la curva ─────────
def test_idf_ilustrativa_sale_no_dimensionable():
    r = calcular_hidrologia(HidrologiaRequest(**ILUSTRATIVA))
    assert r.estado_idf == "NO_DIMENSIONABLE" and r.advertencias[0].startswith("NO DIMENSIONABLE")
    assert "sin estación" in r.fuente_idf and r.model_dump(mode="json")["estado_idf"] == "NO_DIMENSIONABLE"


def test_idf_de_estacion_a_mano():
    """Kirpich: Tc = 0,0195·850^0,77/0,05^0,385 = 11,13 min. I = 2500/(11,13 + 20)^0,9; Q = C·I·A/360."""
    tc = 0.0195 * 850 ** 0.77 / 0.05 ** 0.385
    i = 2500 / (tc + 20) ** 0.9
    r = calcular_hidrologia(HidrologiaRequest(**ESTACION))
    assert r.intensidad_mm_h == pytest.approx(i, abs=0.01)
    assert r.caudal_diseno_m3s == pytest.approx(0.55 * i * 45 / 360, rel=1e-4)
    assert r.estado_idf == "FUENTE_DECLARADA" and "29045190" in r.fuente_idf and "Gumbel" in r.fuente_idf
    assert any("no la comprobó" in a for a in r.advertencias)


def test_idf_de_estacion_no_extrapola_ni_mezcla():
    for cambio, msj in ((dict(duracion_min_min=30), "no se extrapola"), (dict(periodo_retorno_anos=50), "período de retorno")):
        with pytest.raises(ValueError, match=msj):
            calcular_hidrologia(HidrologiaRequest(**{**CUENCA, "curva_idf": {**CURVA, **cambio}}))
    for mal in (CUENCA, {**ESTACION, "region_idf": "caribe"}):
        with pytest.raises(ValueError, match="no ambas ni ninguna"):
            calcular_hidrologia(HidrologiaRequest(**mal))
    for falta in ("estacion", "periodo_datos", "metodo_ajuste", "fuente"):
        with pytest.raises(ValidationError, match=falta):
            HidrologiaRequest(**{**CUENCA, "curva_idf": {k: v for k, v in CURVA.items() if k != falta}})


# ───────── #1222: K1 y K2 ─────────
@pytest.mark.parametrize("hab,k1,k2", [(12_500, 1.3, 1.6), (12_501, 1.2, 1.5)])
def test_sin_factores_es_escenario_preliminar(hab, k1, k2):
    r = calcular_caudales(CaudalesRequest(poblacion_diseno=hab, altura_msnm=50))
    assert (r.fmd, r.fmh, r.origen_factores) == (k1, k2, "tope_normativo")
    assert any("PRELIMINAR" in a and "macromedición" in a for a in r.advertencias)


def test_factores_declarados():
    base = dict(poblacion_diseno=13784, altura_msnm=50, factor_k1=1.12, factor_k2=1.4, origen_factores="macromedicion",
                respaldo_factores="Macromedidor de salida del tanque, 2023-2025, 98 % de días")
    r = calcular_caudales(CaudalesRequest(**base))
    assert r.Qmd_ls == pytest.approx(1.12 * r.Qp_ls, rel=1e-4) and r.Qmh_ls == pytest.approx(1.4 * r.Qmd_ls, rel=1e-4)
    assert r.origen_factores == "macromedicion" and "98 %" in r.respaldo_factores
    assert not any("PRELIMINAR" in a for a in r.advertencias)
    alto = calcular_caudales(CaudalesRequest(**{**base, "factor_k1": 1.35}))
    assert any("K1 = 1.35 supera el máximo de 1.2" in a for a in alto.advertencias)
    with pytest.raises(ValidationError, match="van juntos"):
        CaudalesRequest(**{k: v for k, v in base.items() if k != "respaldo_factores"})


# ───────── #1199: memoria ─────────
def test_memoria_ilustrativa_no_atribuye_nada_al_ideam(texto_pdf):
    t = texto_pdf(dict(hidrologia=ILUSTRATIVA))
    assert "calibrada" not in t and "sin cita verificable a un estudio IDEAM" in t
    assert t.count("NO DIMENSIONABLE") >= 3        # rótulo de la sección, advertencia y resumen final


def test_memoria_con_curva_de_estacion(texto_pdf):
    t = texto_pdf(dict(hidrologia=ESTACION))
    assert "NO DIMENSIONABLE" not in t
    for x in ("29045190", "1985-2015", "Gumbel", "no la comprobó"):
        assert x in t, x


def test_memoria_imprime_los_resultados_del_motor(texto_pdf):
    """El defecto original: con las respuestas reales las celdas salían con «—»."""
    m = ModulosMemoria(**MODULOS_EJ)
    t = texto_pdf(MODULOS_EJ, meta=dict(municipio="Soledad"))
    for titulo, req, resp in calcular_modulos(m):
        assert titulo.split(":")[0] in t
        for campo, v in resp.model_dump().items():
            if isinstance(v, float):
                assert _valor(v) in t, (titulo, campo, _valor(v))
        for a in getattr(resp, "advertencias", []):
            assert " ".join(a.split()[:4]) in t, (titulo, a)


def test_todos_los_modulos_tienen_motor_y_solicitud():
    assert list(MODULOS) == list(ModulosMemoria.model_fields)


def test_memoria_no_acepta_resultados_ni_queda_vacia():
    for mal in ({}, dict(hidrologia=dict(caudal_diseno_m3s=99)), dict(inventado=dict(a=1))):
        with pytest.raises(ValidationError):
            SolicitudMemoria(modulos=mal)
    with pytest.raises(ValueError, match="Hidrología"):
        calcular_modulos(ModulosMemoria(hidrologia={**CUENCA, "region_idf": "caribe"}))


def test_marcado_se_imprime_como_texto(texto_pdf):
    marcado = '<img src="http://127.0.0.1:9/x.png"/> Soledad & cía'
    t = texto_pdf(dict(caudales=MODULOS_EJ["caudales"]), meta=dict(municipio=marcado), ingeniero=dict(nombre=marcado))
    assert t.count("Soledad & cía") == 2 and "img src=" in t


def test_rotulos():
    assert _rotulo("caudal_diseno_ls") == "Caudal diseño (L/s)" and _rotulo("Qmd_ls") == "Qmd (L/s)"
    assert _rotulo("intensidad_mm_h") == "Intensidad (mm/h)" and _valor(True) == "Sí"


@pytest.mark.parametrize("modulo, datos, contrato", [
    ("ptar", dict(caudal_acueducto_ls=50, poblacion_diseno=5000, factor_retorno=0.8, temperatura_agua_c=24, tecnologia="uasb", tipo_cuerpo_receptor="rio"), "ptar_contrato"),
    ("ptar", dict(caudal_acueducto_ls=50, poblacion_diseno=5000, factor_retorno=0.8, tecnologia="laguna_facultativa", tipo_cuerpo_receptor="rio", dbo5_cruda_mg_l=250,
                  temperatura_agua_c=25, profundidad_laguna_m=2), "ptar_contrato"),
    ("ptap", dict(caudal_diseno_ls=32.5, turbidez_cruda_ntu=80, color_crudo_uc=15, ph_crudo=7, temperatura_c=27), "ptap_contrato")])
def test_memoria_lleva_los_supuestos_del_contrato(texto_pdf, modulo, datos, contrato):
    """#1614: el PDF imprime cada supuesto y cada borde de dominio que devuelve la API."""
    import src.contrato_saneamiento as cs
    m = ModulosMemoria(**{modulo: datos})
    c = getattr(cs, contrato)(getattr(m, modulo))
    def plano(x):                                   # el PDF pasa los subíndices y exponentes a cifras en otro tamaño
        return re.sub(r"\s+", "", x.translate(str.maketrans("₂₃₄₅⁻¹²³", "2345-123")))
    t = plano(texto_pdf({modulo: datos}))
    assert c.supuestos and plano("Supuestos del cálculo") in t
    for x in list(c.supuestos) + list(c.valor["borde_dominio"]):
        assert plano(" ".join(x.split()[:5])) in t, x
    estimada = any("DBO5 estimada" in x for x in c.supuestos)
    assert estimada == (modulo == "ptar" and "dbo5_cruda_mg_l" not in datos) and estimada == ("DBO5estimada" in t)


def test_simbolos_que_helvetica_no_tiene():
    """Salían como un cuadro negro. Los datos con marcado siguen impresos como texto."""
    assert _txt("DBO₅ a 20 d⁻¹ < 5 m³") == "DBO<sub>5</sub> a 20 d<super>-1</super> &lt; 5 m³"
    assert _txt("⚠ Área") == "Área" and _txt("10⁻³") == "10<super>-3</super>" and _txt("<b>x</b>") == "&lt;b&gt;x&lt;/b&gt;"
