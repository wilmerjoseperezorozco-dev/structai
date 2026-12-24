"""Requisitos NSR-10 J (#336 F1), casos calculados a mano con las tablas transcritas en src/tablas_j.py."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import requisitos as rq  # noqa: E402
from src import tablas_j as T  # noqa: E402


def _ex(xs, sistema):
    return next(x for x in xs if x.sistema == sistema)


# --- J.3.3: categoría de riesgo
def test_oficinas_de_8_pisos_y_5000_m2_son_categoria_I():
    r = rq.categoria_riesgo("C-1", 8, 5000.0)          # C-1, AT > 1500, columna ≥ 7 pisos
    assert r.valor == "I" and r.numeral == "Tabla J.3.3-1"


def test_oficinas_de_3_pisos_y_1200_m2_son_categoria_III():
    assert rq.categoria_riesgo("C-1", 3, 1200.0).valor == "III"     # AT < 1500, 3 pisos


def test_en_el_limite_de_area_se_usa_la_fila_mas_exigente():
    assert rq.categoria_riesgo("C-1", 3, 1500.0).valor == "II"      # fila AT > 1500 con 3 pisos


def test_mas_de_10_pisos_depende_de_alarmas_y_rociadores():
    assert rq.categoria_riesgo("R-2", 12, 9000.0).valor == "I"
    r = rq.categoria_riesgo("R-2", 12, 9000.0, alarmas_y_rociadores=True)
    assert r.valor == "II" and r.numeral == "J.3.3.1.2(a)"


def test_filas_sin_verificar_no_clasifican():
    assert rq.categoria_riesgo("C-2", 2, 300.0).valor is None
    r = rq.categoria_riesgo("R-2", 5, 3000.0, area_unidad_promedio_m2=80.0)
    assert r.valor is None and "sin verificar" in r.motivo


def test_fabril_por_potencial_combustible():
    assert rq.categoria_riesgo("F-1", 2, 800.0, cc_mj_m2=3000.0).valor == "II"     # 2000 < Cc < 4000, 2 pisos
    assert rq.categoria_riesgo("F-1", 2, 800.0).valor is None                     # falta Cc


def test_exenciones_j333():
    # #977: 900 m² en 2 pisos sin el área del piso mayor no basta (520 + 380 promedia 450 y el de 520 excede)
    r = rq.exento_cuantificacion(rq.Edificacion("C-1", 2, 7.0, 900.0))
    assert r.valor is None and "area_max_piso_m2" in r.motivo
    assert rq.exento_cuantificacion(rq.Edificacion("C-1", 2, 7.0, 900.0, area_max_piso_m2=450.0)).valor is True
    assert rq.exento_cuantificacion(rq.Edificacion("C-1", 2, 7.0, 900.0, area_max_piso_m2=520.0)).valor is False
    assert rq.exento_cuantificacion(rq.Edificacion("C-1", 2, 7.0, 1200.0)).valor is False    # 600 m²/piso
    assert rq.exento_cuantificacion(rq.Edificacion("R-2", 3, 8.4, 2000.0)).numeral == "J.3.3.3.3"


# --- J.3.4-3 y J.3.5
def test_horas_requeridas_por_categoria():
    assert rq.horas_requeridas("I")["estructura_portante"] == 2.0
    assert rq.horas_requeridas("II")["estructura_portante"] == 1.5
    assert rq.horas_requeridas("III")["muro_interior_no_portante"] is None


def test_concreto_15_h_siliceo_a_mano():
    v = rq.verificar_concreto(1.5, columnas_mm=((300, 300), (200, 200)), losa_mm=100.0, recub_losa_mm=20.0,
                              vigas=((300, 40.0),))
    col_ok, col_mal, losa, rec_losa, viga = v
    assert (col_ok.requerido, col_ok.cumple) == (230, True)
    assert col_mal.cumple is False
    assert (losa.requerido, losa.cumple) == (110, False)            # J.3.5-2 silíceo 1½ h
    assert (rec_losa.requerido, rec_losa.cumple) == (20, True)      # J.3.5-3 no restringida 1½ h
    assert (viga.requerido, viga.cumple) == (20, True)              # J.3.5-5 ancho ≥ 250


def test_columna_alargada_reduce_la_dimension_minima():
    v = rq.verificar_concreto(2.0, columnas_mm=((200, 1000),))[0]
    assert v.requerido == 200 and v.cumple and "950" in v.nota


def test_recubrimiento_de_viga_interpolado():
    v = rq.verificar_concreto(1.5, vigas=((155.0, 24.0),))[0]       # entre 130 (30) y 180 (20): 25 mm
    assert v.requerido == pytest.approx(25.0) and v.cumple is False


def test_viga_angosta_sin_restriccion_no_alcanza_3_h():
    v = rq.verificar_concreto(3.0, vigas=((130.0, 50.0),))[0]
    assert v.requerido is None and v.cumple is False


# --- J.4.3
def test_multifamiliar_de_10_pisos_con_parqueadero():
    xs = rq.sistemas_exigidos(rq.Edificacion("R-2", 10, 28.0, 6000.0, estacionamiento_bajo=True))
    roc = _ex(xs, "rociadores")
    assert roc.exigido and roc.numerales == ["J.4.3.8.1(a)", "J.4.3.8.1(b)"]
    assert "zonas comunes" in roc.alcance and "estacionamiento" in roc.alcance
    assert _ex(xs, "tomas_fijas_mangueras").exigido and _ex(xs, "extintores").exigido
    assert _ex(xs, "estaciones_manguera_38mm").numerales == ["J.4.3.8.2(c)"]


def test_multifamiliar_de_5_pisos_solo_extintores():
    xs = rq.sistemas_exigidos(rq.Edificacion("R-2", 5, 14.0, 2500.0))
    assert not _ex(xs, "rociadores").exigido and not _ex(xs, "tomas_fijas_mangueras").exigido
    assert _ex(xs, "extintores").exigido


def test_oficinas_de_7_pisos_requieren_rociadores():
    xs = rq.sistemas_exigidos(rq.Edificacion("C-1", 7, 21.0, 7000.0))
    assert _ex(xs, "rociadores").numerales == ["J.4.3.2.1(d)"]
    xs6 = rq.sistemas_exigidos(rq.Edificacion("C-1", 6, 18.0, 6000.0))
    assert not _ex(xs6, "rociadores").exigido                      # ni > 6 pisos ni > 18 m


def test_uso_mixto_une_las_exigencias():
    xs = rq.sistemas_exigidos(rq.Edificacion("M", 8, 24.0, 8000.0, usos_mixtos=("C-2", "R-2")))
    roc = _ex(xs, "rociadores")
    assert roc.exigido and roc.numerales[0] == "J.4.3.6"
    assert any("uso C-2" in n for n in roc.numerales) and any("uso R-2" in n for n in roc.numerales)


def test_grupo_sin_numeral_propio_lo_dice():
    xs = rq.sistemas_exigidos(rq.Edificacion("E", 2, 6.0, 400.0))
    assert not any(x.exigido for x in xs) and "no tiene numeral propio" in xs[0].nota


def test_hay_celdas_pendientes_de_verificar():
    assert len(T.VERIFICAR) >= 4 and T.J33_1["C-2"][1][2] is None


# --- #977: límite por piso, no por promedio
def test_j333_area_total_menor_al_limite_basta_sin_detalle():
    assert rq.exento_cuantificacion(rq.Edificacion("C-1", 2, 7.0, 480.0)).numeral == "J.3.3.3.1"


def test_j333_un_piso_usa_el_area_total():
    assert rq.exento_cuantificacion(rq.Edificacion("C-1", 1, 3.5, 520.0)).valor is False
    assert rq.exento_cuantificacion(rq.Edificacion("C-1", 1, 3.5, 500.0)).valor is True


def test_j3336_grupo_f_igual_regla():
    assert rq.exento_cuantificacion(rq.Edificacion("F-2", 2, 8.0, 1800.0)).valor is None
    assert rq.exento_cuantificacion(rq.Edificacion("F-2", 2, 8.0, 1800.0, area_max_piso_m2=1000.0)).numeral == "J.3.3.3.6"
    assert rq.exento_cuantificacion(rq.Edificacion("F-2", 2, 8.0, 1800.0, area_max_piso_m2=1100.0)).valor is False


def test_j333_otra_exencion_se_concede_aunque_falte_el_area_por_piso():
    e = rq.Edificacion("C-1", 2, 7.0, 900.0, estructura_incombustible=True, cc_mj_m2=200.0)
    assert rq.exento_cuantificacion(e).numeral == "J.3.3.3.8"


@pytest.mark.parametrize("a_max", [300.0, 1000.0, 0.0, float("nan")])
def test_j333_area_max_piso_incoherente_falla(a_max):
    with pytest.raises(ValueError, match="area_max_piso_m2"):
        rq.exento_cuantificacion(rq.Edificacion("C-1", 2, 7.0, 900.0, area_max_piso_m2=a_max))


@pytest.mark.parametrize("pisos", [0, -1, True, False, 1.5, 2.0])
def test_pisos_invalidos_se_rechazan_750(pisos):
    """#750: antes pisos=0 se recortaba a la columna de un piso y C-1 de 400 m² salía exenta (J.3.3.3.1)."""
    with pytest.raises(ValueError, match="pisos"):
        rq.Edificacion("C-1", pisos, 3.0, 400.0)
    with pytest.raises(ValueError, match="pisos"):
        rq.categoria_riesgo("C-1", pisos, 400.0)


@pytest.mark.parametrize("campo, valor", [("altura_m", 0.0), ("altura_m", float("nan")), ("area_total_m2", -1.0),
                                          ("area_total_m2", float("inf")), ("pisos_bajo_calle", -1),
                                          ("pisos_bajo_calle", 0.5), ("area_piso_bajo_calle_m2", -3.0),
                                          ("aislamiento_m", float("nan")), ("cc_mj_m2", -10.0)])
def test_magnitudes_invalidas_se_rechazan_750(campo, valor):
    base = dict(subgrupo="C-1", pisos=2, altura_m=7.0, area_total_m2=900.0)
    base[campo] = valor
    with pytest.raises(ValueError, match=campo):
        rq.Edificacion(**base)


def test_validos_conservan_su_fila_750():
    assert rq.exento_cuantificacion(rq.Edificacion("C-1", 1, 3.5, 500.0)).valor is True
    assert rq.categoria_riesgo("C-1", 1, 1200.0).valor == rq.categoria_riesgo("C-1", 1, 1200.0).valor
    assert rq.categoria_riesgo("C-1", 8, 5000.0).valor == rq.categoria_riesgo("C-1", 7, 5000.0).valor   # "7 o más"
    assert rq.Edificacion("C-1", 2, 7.0, 900.0).aislamiento_m is None                              # #980: no informado


# ── #981: pisos bajo calle no informados ≠ cero ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("sub, sistema, numeral", [("I-3", "rociadores", "J.4.3.4.1(e)"),
                                                   ("I-1", "tomas_fijas_mangueras", "J.4.3.4.2(b)"),
                                                   ("L-2", "tomas_fijas_mangueras", "J.4.3.5.2(b)")])
def test_bajo_calle_omitido_es_indeterminado_981(sub, sistema, numeral):
    x = _ex(rq.sistemas_exigidos(rq.Edificacion(sub, 2, 6.0, 800.0)), sistema)
    assert x.exigido is None and x.estado == "indeterminado" and numeral in x.nota
    cero = _ex(rq.sistemas_exigidos(rq.Edificacion(sub, 2, 6.0, 800.0, pisos_bajo_calle=0)), sistema)
    assert cero.exigido is False and cero.estado == "no_exigido"                # declarado 0: sí se concluye
    n = 2 if sub.startswith("L") else 1
    si = _ex(rq.sistemas_exigidos(rq.Edificacion(sub, 2, 6.0, 800.0, pisos_bajo_calle=n)), sistema)
    assert si.exigido is True and numeral in si.numerales


def test_c2_bajo_calle_omitido_solo_si_el_resto_de_la_regla_se_cumple_981():
    base = dict(subgrupo="C-2", pisos=1, altura_m=4.0, area_total_m2=900.0)
    con = rq.Edificacion(**base, area_piso_bajo_calle_m2=300.0, mercancia_combustible_bajo_calle=True)
    assert _ex(rq.sistemas_exigidos(con), "rociadores").exigido is None
    sin_mercancia = rq.Edificacion(**base, area_piso_bajo_calle_m2=300.0)
    assert _ex(rq.sistemas_exigidos(sin_mercancia), "rociadores").exigido is False   # la conjunción ya es falsa


def test_otra_regla_cumplida_gana_sobre_el_dato_faltante_981():
    x = _ex(rq.sistemas_exigidos(rq.Edificacion("I-3", 2, 6.0, 2500.0)), "rociadores")
    assert x.exigido is True and "J.4.3.4.1(c)" in x.numerales                     # área ≥ 2000 m²


# ── #982: catálogo K.2 ──────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("sub", ["I-99", "C-3", "R-4", "X", "c-1", "", "A-7"])
def test_subgrupo_fuera_de_k2_se_rechaza_982(sub):
    with pytest.raises(ValueError, match="K.2"):
        rq.Edificacion(sub, 2, 6.0, 400.0)
    with pytest.raises(ValueError, match="K.2"):
        rq.categoria_riesgo(sub, 2, 400.0)


def test_usos_mixtos_invalidos_se_rechazan_982():
    with pytest.raises(ValueError, match="K.2"):
        rq.Edificacion("M", 3, 9.0, 900.0, usos_mixtos=("C-2", "I-99"))
    with pytest.raises(ValueError, match="no puede contener M"):
        rq.Edificacion("M", 3, 9.0, 900.0, usos_mixtos=("M",))


@pytest.mark.parametrize("sub", ["I-4", "I-5"])
def test_i4_i5_rociadores_requieren_criterio_982(sub):
    x = _ex(rq.sistemas_exigidos(rq.Edificacion(sub, 2, 6.0, 800.0, pisos_bajo_calle=0)), "rociadores")
    assert x.exigido is None and "J.4.3.4.1(f)" in x.nota


def test_subgrupo_valido_sin_numeral_es_indeterminado_982():
    xs = rq.sistemas_exigidos(rq.Edificacion("E", 2, 6.0, 400.0))
    assert all(x.exigido is None and x.estado == "indeterminado" for x in xs)


def test_grupo_m_propaga_lo_indeterminado_982():
    xs = rq.sistemas_exigidos(rq.Edificacion("M", 2, 6.0, 800.0, usos_mixtos=("C-1", "I-3")))
    assert _ex(xs, "rociadores").exigido is None                    # I-3 sin pisos bajo calle informados
    xs2 = rq.sistemas_exigidos(rq.Edificacion("M", 2, 6.0, 800.0, usos_mixtos=("C-1", "I-3"), pisos_bajo_calle=1))
    assert _ex(xs2, "rociadores").exigido is True


# ── #980: aislamiento no informado ≠ sin vecinos ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("sub, numeral", [("A-1", "J.4.3.1.1(c)"), ("F-1", "J.4.3.3.1(d)")])
def test_aislamiento_no_informado_queda_pendiente_980(sub, numeral):
    def roc(**k):
        e = rq.Edificacion(sub, 1, 4.0, 300.0, pisos_bajo_calle=0, **k)
        return next(x for x in rq._por_subgrupo(e, sub) if x.sistema == "rociadores")
    assert (numeral, "aislamiento_m") in roc().pendientes
    assert numeral in roc(aislamiento_m=10.0).numerales
    libre = roc(aislamiento_m=math.inf)
    assert numeral not in libre.numerales and not libre.pendientes
