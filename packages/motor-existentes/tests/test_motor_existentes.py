"""Pruebas de motor-existentes (#549 F1), con las cuentas a mano.

Caso base (CASO): calidad regular (φc = 0,8), estado bueno (φe = 1,0), pórtico de concreto DMO con R de A.3 = 5,0 e
información buena; el ingeniero asigna R′ = 4,0 (≤ 5,0). Construida en 1990 (Decreto 1400), grupo II, nivel
equivalente a nueva → A.10.9.2.3 (a): IS ≤ 1 e IF ≤ 1,5.
- Columna C1, cortante: Su = 60 + 200/4 = 110 kN; Nef = 0,8·1,0·150 = 120 kN; IS = 110/120 = 0,9167.
- Viga V1, flexión (no crítica): Su = 80 + 120/4 = 110 kN·m; Nef = 0,8·100 = 80; IS = 1,375 (no gobierna la estructura).
- Pisos: 1,8/1,0 % → IF 1,8 > 1,5 en el piso 2; 1,2/1,0 → 1,2 en el piso 1.
"""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import SolicitudEvaluacionExistente, epoca, evaluacion_contrato  # noqa: E402

CASO = dict(
    calidad_diseno_construccion="regular", estado_estructura="bueno", fecha_diseno_construccion="1990-06-01",
    grupo_uso="II", nivel_seguridad="equivalente_nueva", sistema_estructural="Pórtico de concreto DMO",
    r_sistema_a3=5.0, informacion_diseno_original="buena", r_prima_ingeniero=4.0,
    elementos=[
        dict(id="C1", efecto="cortante", unidad="kN", demanda_no_sismica=60.0, fuerza_sismica_fs=200.0,
             resistencia_existente=150.0, critico_estabilidad=True),
        dict(id="V1", efecto="flexion", unidad="kN·m", demanda_no_sismica=80.0, fuerza_sismica_fs=120.0,
             resistencia_existente=100.0, critico_estabilidad=False),
    ],
    pisos=[dict(piso="1", deriva_calculada=1.2, deriva_permitida=1.0),
           dict(piso="2", deriva_calculada=1.8, deriva_permitida=1.0)],
)


DEFL = [dict(id="L1", deflexion_calculada=8.0, deflexion_permitida=12.5)]


def _r(**cambios):
    return evaluacion_contrato(SolicitudEvaluacionExistente(**{**CASO, **cambios}))


def test_caso_a_mano():
    v = _r().valor
    assert (v.phi_c, v.phi_e, v.r_prima, v.epoca) == (0.8, 1.0, 4.0, "decreto_1400")
    c1, v1 = v.elementos
    assert c1.solicitacion_equivalente == pytest.approx(110.0) and c1.resistencia_efectiva == pytest.approx(120.0)
    assert c1.indice_sobreesfuerzo == pytest.approx(110 / 120)
    assert v1.indice_sobreesfuerzo == pytest.approx(1.375)
    assert v.indice_sobreesfuerzo_estructura == pytest.approx(110 / 120) and v.elemento_gobernante == "C1 (cortante)"
    assert v.indice_flexibilidad_derivas == pytest.approx(1.8)
    assert v.limite_indice_flexibilidad == 1.5 and v.limite_flexibilidad_inclusivo
    assert v.indices_dentro_del_limite is False          # IF 1,8 > 1,5


def test_decreto_1400_if_exactamente_1_5_esta_dentro():
    r = _r(pisos=[dict(piso="1", deriva_calculada=1.5, deriva_permitida=1.0)], deflexiones=DEFL)
    assert r.valor.indices_dentro_del_limite is True


def test_nsr98_exige_menor_que_uno_estricto():
    r = _r(fecha_diseno_construccion="2001-03-01", pisos=[dict(piso="1", deriva_calculada=1.0, deriva_permitida=1.0)])
    assert r.valor.epoca == "nsr98" and r.valor.limite_indice_flexibilidad == 1.0
    assert r.valor.indices_dentro_del_limite is False    # «menores que la unidad»: 1,0 no basta


@pytest.mark.parametrize("fecha, ep", [("1984-11-30", "antes_decreto_1400"), ("1984-12-01", "decreto_1400"),
                                        ("1998-02-18", "decreto_1400"), ("1998-02-19", "nsr98"), ("2010-12-14", "nsr98")])
def test_fronteras_de_epoca(fecha, ep):
    assert epoca(date.fromisoformat(fecha)) == ep


def test_nsr10_no_se_evalua_con_a10():
    with pytest.raises(ValueError, match="NSR-10"):
        _r(fecha_diseno_construccion="2010-12-15")


def test_seguridad_limitada_exige_memorial_y_no_se_permite_en_nsr98_ni_grupo_iii():
    r = _r(nivel_seguridad="limitada")                                     # Decreto 1400 (b)
    assert r.valor.nivel_permitido and r.valor.memorial_notarial_requerido
    assert r.valor.limite_indice_flexibilidad == 1.0 and not r.valor.limite_flexibilidad_inclusivo
    assert any("notaría" in a for a in r.advertencias)
    for cambios in (dict(fecha_diseno_construccion="2003-01-01"), dict(grupo_uso="III")):
        r2 = _r(nivel_seguridad="limitada", **cambios)
        assert r2.valor.nivel_permitido is False and r2.valor.indices_dentro_del_limite is None
        assert r2.valor.memorial_notarial_requerido is False


def test_grupo_iv_de_cualquier_epoca_exige_menor_que_uno():
    r = _r(grupo_uso="IV", fecha_diseno_construccion="1975-01-01", pisos=[dict(piso="1", deriva_calculada=1.4,
                                                                                deriva_permitida=1.0)])
    assert r.valor.limite_indice_flexibilidad == 1.0 and r.valor.indices_dentro_del_limite is False


def test_antes_de_1984_limitada_permitida_con_memorial():
    r = _r(fecha_diseno_construccion="1970-01-01", nivel_seguridad="limitada")
    assert r.valor.epoca == "antes_decreto_1400" and r.valor.nivel_permitido and r.valor.memorial_notarial_requerido


@pytest.mark.parametrize("cambios, r_esperado", [
    (dict(informacion_diseno_original="ninguna", r_prima_ingeniero=None), 3.75),            # 0,75·5
    (dict(informacion_diseno_original="ninguna", r_prima_ingeniero=None, r_sistema_a3=1.2), 1.0),   # 0,9 → 1
    (dict(mamposteria_no_reforzada=True, r_prima_ingeniero=None), 1.0),
    (dict(informacion_diseno_original="incompleta", r_prima_ingeniero=3.0), 3.0),
])
def test_r_prima(cambios, r_esperado):
    assert _r(**cambios).valor.r_prima == pytest.approx(r_esperado)


@pytest.mark.parametrize("cambios, msg", [
    (dict(r_prima_ingeniero=None), "asigna R′"),
    (dict(r_prima_ingeniero=5.5), "supera el R de A.3"),
    (dict(informacion_diseno_original="ninguna"), "no aplica"),
])
def test_r_prima_incoherente_falla(cambios, msg):
    with pytest.raises(ValidationError, match=msg):
        SolicitudEvaluacionExistente(**{**CASO, **cambios})


def test_r_menor_aumenta_el_indice():
    """Propiedad: menos disipación (R′ menor) → más demanda sísmica → mayor IS."""
    a, b = _r(r_prima_ingeniero=4.0).valor, _r(r_prima_ingeniero=2.0).valor
    assert b.indice_sobreesfuerzo_estructura > a.indice_sobreesfuerzo_estructura


@pytest.mark.parametrize("calidad, estado, factor", [("buena", "bueno", 1.0), ("mala", "malo", 0.36),
                                                     ("regular", "malo", 0.48)])
def test_tabla_a10_4_1(calidad, estado, factor):
    v = _r(calidad_diseno_construccion=calidad, estado_estructura=estado).valor
    assert v.elementos[0].resistencia_efectiva == pytest.approx(factor * 150.0)


def test_sin_derivas_o_sin_criticos_no_es_concluyente():
    r = _r(pisos=[])
    assert r.valor.indices_dentro_del_limite is None and any("no es concluyente" in a for a in r.advertencias)
    sin_crit = [dict(CASO["elementos"][0], critico_estabilidad=False)]
    r2 = _r(elementos=sin_crit)
    assert r2.valor.indice_sobreesfuerzo_estructura is None and r2.valor.indices_dentro_del_limite is None


def test_patrimonio_grupos_i_ii_no_concluye_pero_iii_si():
    assert _r(patrimonio_historico=True).valor.indices_dentro_del_limite is None
    assert _r(patrimonio_historico=True, grupo_uso="III").valor.indices_dentro_del_limite is False


def test_deflexiones_verticales_tambien_cuentan():
    pisos_ok = [dict(piso="1", deriva_calculada=0.5, deriva_permitida=1.0)]
    r = _r(pisos=pisos_ok, deflexiones=[dict(id="L1", deflexion_calculada=20.0, deflexion_permitida=12.5)])
    assert r.valor.indice_flexibilidad_deflexiones == pytest.approx(1.6) and r.valor.indices_dentro_del_limite is False


def test_ninguna_salida_dice_segura():
    texto = str(_r().model_dump()).lower()
    assert "segura" in texto and "no dicen que una edificación sea segura" in texto    # solo como negación
    assert texto.count("segura") == texto.count("sea segura")


@pytest.mark.parametrize("campo, valor", [("resistencia_existente", 0.0), ("demanda_no_sismica", -1.0),
                                           ("fuerza_sismica_fs", float("nan")), ("resistencia_existente", True)])
def test_entradas_invalidas(campo, valor):
    el = dict(CASO["elementos"][0], **{campo: valor})
    with pytest.raises(ValidationError):
        SolicitudEvaluacionExistente(**{**CASO, "elementos": [el]})


def test_sobreesfuerzo_igual_a_uno_segun_el_numeral_1645():
    """A.10.9.2.3 (a): «no puede exceder la unidad»; en .1, .2, .3 (b) y .4 debe ser menor que la unidad."""
    pisos = [dict(piso="1", deriva_calculada=0.5, deriva_permitida=1.0)]

    def dentro(resistencia, **k):       # Su = 60 + 200/4 = 110; Nef = 0,8·R
        el = [{**CASO["elementos"][0], "resistencia_existente": resistencia}]
        return _r(elementos=el, pisos=pisos, deflexiones=DEFL, **k).valor.indices_dentro_del_limite

    assert dentro(137.5) is True and dentro(137.0) is False and dentro(138.0) is True
    assert dentro(137.5, fecha_diseno_construccion="2001-03-01") is False
    assert dentro(138.0, fecha_diseno_construccion="2001-03-01") is True


def test_sin_deflexiones_no_se_da_por_dentro_1646():
    pisos = [dict(piso="1", deriva_calculada=0.5, deriva_permitida=1.0)]
    r = _r(pisos=pisos)
    assert r.valor.indices_dentro_del_limite is None and any("Sin deflexiones verticales" in a for a in r.advertencias)
    assert _r(pisos=pisos, deflexiones=DEFL).valor.indices_dentro_del_limite is True
    assert _r().valor.indices_dentro_del_limite is False      # la deriva ya se pasa: no hace falta la deflexión para saberlo
