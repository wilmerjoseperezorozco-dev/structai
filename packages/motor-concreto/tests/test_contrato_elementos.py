"""Viga y columna sueltas (#445). Criterios preregistrados en el issue antes de implementar.

1. Identidad: en 200 demandas aleatorias por elemento, el contrato devuelve los mismos armados y verificaciones que la
   llamada directa a diseno_viga.disenar / columna.disenar_columna (la física no se duplica).
2. Casos a mano (error ≤ 1 %):
   - Viga: φMn = 0,9·As·fy·(d − a/2), a = As·fy/(0,85·f'c·b), d = h − rec − d_estribo − d_barra/2, con las áreas
     π·d²/4 de las barras (#3 = 9,5 mm, #5 = 15,9 mm …).
   - Columna: φPn,máx = 0,75·0,65·[0,85·f'c·(Ag − Ast) + fy·Ast] (C.10-2) es el tope del diagrama.
3. Rechazos: DES sin nudo; materiales fuera de rango.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest
from pydantic import ValidationError

from src import schemas_salida as sal
from src.columna import disenar_columna
from src.contrato_elementos import (SolicitudColumnaConcreto, SolicitudVigaConcreto, columna_contrato, demanda_columna, demanda_viga,
                                    viga_contrato)
from src.diseno_viga import disenar
from src.viga import AREA_MM2, DIAMETRO_MM, Materiales

MAT = dict(fc_mpa=21.0, fy_mpa=420.0, fyt_mpa=420.0)
VIGA = dict(b_mm=300, h_mm=500, nivel="DMI", materiales=MAT, recubrimiento_mm=40,
            demanda=dict(luz_libre_m=5.6, m_neg_apoyo_kn_m=120, m_pos_apoyo_kn_m=0, m_pos_vano_kn_m=90, v_max_kn=110,
                         v_gravedad_kn=110, w_gravedad_kn_m=36, v_centro_kn=80))
COMB = [dict(pu_kn=900, m_gravedad_sup_kn_m=40, m_gravedad_inf_kn_m=-30, con_sismo=False),
        dict(pu_kn=700, m_gravedad_sup_kn_m=25, m_gravedad_inf_kn_m=-20, m_sismo_sup_kn_m=110, m_sismo_inf_kn_m=-120,
             con_sismo=True),
        dict(pu_kn=500, m_gravedad_sup_kn_m=25, m_gravedad_inf_kn_m=-20, m_sismo_sup_kn_m=-110, m_sismo_inf_kn_m=120,
             con_sismo=True)]
COLUMNA = dict(h_mm=450, b_mm=450, nivel="DMI", materiales=MAT, recubrimiento_mm=40, combinaciones=COMB, v_max_kn=80,
               v_sismo_kn=60, delta_s=1.0, k=1.0, luz_libre_m=2.6, beta_dns=0.7)


def _firma_viga(d):
    return (d.dia, d.n_sup, d.n_inf, d.estribo_dia, d.s_conf, d.s_centro, d.n_estribos,
            tuple((v.nombre, v.demanda, v.capacidad, v.cumple, v.norma) for v in d.verificaciones))


def _firma_col(d):
    return (d.dia, d.n_cara, d.estribo, d.s_conf, d.s_fuera, d.lo_mm, d.n_estribos,
            tuple((v.nombre, v.demanda, v.capacidad, v.cumple, v.norma) for v in d.verificaciones))


def _salida_viga(a):
    return (a.barra, a.n_superior, a.n_inferior, a.estribo, a.s_confinamiento_mm, a.s_centro_mm, a.n_estribos,
            tuple((v.nombre, v.demanda, v.capacidad, v.cumple, v.norma) for v in a.verificaciones))


def _salida_col(a):
    return (a.barra, a.n_por_cara, a.estribo, a.s_confinamiento_mm, a.s_fuera_mm, a.lo_mm, a.n_estribos,
            tuple((v.nombre, v.demanda, v.capacidad, v.cumple, v.norma) for v in a.verificaciones))


def test_identidad_viga_200_aleatorias():
    rnd = random.Random(445)
    factibles = 0
    for _ in range(200):
        nivel = rnd.choice(["DMI", "DMO", "DES"])
        m_neg = rnd.uniform(20, 400)
        cuerpo = dict(b_mm=rnd.choice([250, 300, 350, 400]), h_mm=rnd.choice([400, 450, 500, 600, 700]), nivel=nivel,
                      materiales=dict(fc_mpa=rnd.choice([21, 28, 35]), fy_mpa=420, fyt_mpa=420),
                      recubrimiento_mm=40,
                      demanda=dict(luz_libre_m=rnd.uniform(3, 8), m_neg_apoyo_kn_m=m_neg,
                                   m_pos_apoyo_kn_m=rnd.uniform(0, m_neg), m_pos_vano_kn_m=rnd.uniform(10, 300),
                                   v_max_kn=rnd.uniform(30, 300), v_gravedad_kn=rnd.uniform(20, 200),
                                   w_gravedad_kn_m=rnd.uniform(5, 60), v_centro_kn=rnd.uniform(10, 200)))
        if nivel == "DES":                       # #559 D-04: en DES las columnas son obligatorias
            cuerpo.update(columna_c1_mm=500.0, columna_c2_mm=500.0)
        s = SolicitudVigaConcreto(**cuerpo)
        directo = disenar(s.b_mm, s.h_mm, demanda_viga(s.demanda), s.nivel, Materiales(s.materiales.fc_mpa, 420, 420),
                          recubrimiento=40, columna_c1=s.columna_c1_mm, columna_c2=s.columna_c2_mm)
        r = viga_contrato(s)
        assert sorted(map(_firma_viga, directo)) == sorted(map(_salida_viga, r.valor.armados))
        assert r.valor.factible == bool(directo)
        factibles += bool(directo)
    assert 20 < factibles < 200  # la muestra recorre factibles y no factibles


def test_identidad_columna_200_aleatorias():
    rnd = random.Random(4450)
    factibles = fuera = 0
    for _ in range(200):
        nivel = rnd.choice(["DMI", "DMO", "DES"])
        comb = [dict(pu_kn=rnd.uniform(100, 3000), m_gravedad_sup_kn_m=rnd.uniform(-80, 80),
                     m_gravedad_inf_kn_m=rnd.uniform(-80, 80), m_sismo_sup_kn_m=rnd.uniform(-250, 250),
                     m_sismo_inf_kn_m=rnd.uniform(-250, 250), con_sismo=bool(i % 2)) for i in range(4)]
        cuerpo = dict(h_mm=rnd.choice([300, 350, 400, 450, 500, 600]), b_mm=rnd.choice([300, 400, 500]), nivel=nivel,
                      materiales=dict(fc_mpa=rnd.choice([21, 28]), fy_mpa=420, fyt_mpa=420), recubrimiento_mm=40,
                      combinaciones=comb, v_max_kn=rnd.uniform(20, 200), v_sismo_kn=rnd.uniform(0, 150),
                      delta_s=rnd.uniform(1.0, 1.3), k=rnd.uniform(1.0, 2.0), luz_libre_m=rnd.uniform(2.4, 4.0),
                      beta_dns=rnd.uniform(0.5, 0.8))
        if nivel == "DES":
            cuerpo["nudo"] = dict(interior=rnd.random() < 0.5, suma_mnb_kn_m=rnd.uniform(50, 400),
                                  pu_columna_superior_kn=[rnd.uniform(50, 2000) for _ in range(2)])
        s = SolicitudColumnaConcreto(**cuerpo)
        m = Materiales(s.materiales.fc_mpa, 420, 420)
        mnb = s.nudo.suma_mnb_kn_m if s.nudo else 0.0
        directo = disenar_columna(s.h_mm, s.b_mm, demanda_columna(s), nivel, m, recubrimiento=40, mnb_int=mnb,
                                  mnb_ext=mnb)
        try:
            r = columna_contrato(s)
        except ValueError as e:                     # segundo orden > 1,4 × primer orden (C.10.10.2.1, #485)
            assert "C.10.10.2.1" in str(e) and directo == []
            fuera += 1
            continue
        assert sorted(map(_firma_col, directo)) == sorted(map(_salida_col, r.valor.armados))
        factibles += bool(directo)
    assert 20 < factibles < 200 and fuera < 200


def test_viga_a_mano_flexion_y_orden():
    r = viga_contrato(SolicitudVigaConcreto(**VIGA))
    assert r.valor.factible
    a = r.valor.armados[0]
    d = 500 - 40 - DIAMETRO_MM[a.estribo] - DIAMETRO_MM[a.barra] / 2
    As = a.n_inferior * math.pi / 4 * DIAMETRO_MM[a.barra] ** 2
    a_whitney = As * 420 / (0.85 * 21 * 300)
    phi_mn = 0.9 * As * 420 * (d - a_whitney / 2) / 1e6
    v = next(x for x in a.verificaciones if x.nombre.startswith("Flexión inferior"))
    assert math.isclose(v.capacidad, phi_mn, rel_tol=0.01) and v.capacidad >= 90
    aceros = [x.as_superior_mm2 + x.as_inferior_mm2 for x in r.valor.armados]
    assert aceros == sorted(aceros)


def test_columna_a_mano_tope_del_diagrama():
    r = columna_contrato(SolicitudColumnaConcreto(**COLUMNA))
    assert r.valor.factible and r.valor.diagrama_primer_armado
    a = r.valor.armados[0]
    ast = a.n_barras * AREA_MM2[a.barra]
    p_max = 0.75 * 0.65 * (0.85 * 21 * (450 * 450 - ast) + 420 * ast) / 1e3
    assert math.isclose(max(p.phi_pn_kn for p in r.valor.diagrama_primer_armado), p_max, rel_tol=0.01)
    assert math.isclose(a.cuantia, ast / (450 * 450), rel_tol=1e-9)


def test_no_factible_lo_dice_sin_inventar():
    enorme = {**VIGA, "demanda": {**VIGA["demanda"], "m_neg_apoyo_kn_m": 5000}}
    r = viga_contrato(SolicitudVigaConcreto(**enorme))
    assert not r.valor.factible and r.valor.armados == [] and r.advertencias
    esbelta = {**COLUMNA, "h_mm": 200, "b_mm": 200, "k": 3.0, "luz_libre_m": 20}
    r = columna_contrato(SolicitudColumnaConcreto(**esbelta))
    assert not r.valor.factible and "esbelta" in r.advertencias[0] and r.valor.diagrama_primer_armado is None


def test_viga_de_gran_altura_avisa_c_10_7_1():
    """C.10.7.1 (#505): con ℓn ≤ 4h no hay armado y el aviso nombra la viga de gran altura, no "aumente h"."""
    corta = {**VIGA, "demanda": {**VIGA["demanda"], "luz_libre_m": 2.0}}     # 4h = 2,0 m
    r = viga_contrato(SolicitudVigaConcreto(**corta))
    assert not r.valor.factible and len(r.advertencias) == 2          # #1051: ambas razones se conservan
    assert "gran altura" in r.advertencias[0] and "C.10.7.1" in r.advertencias[0]
    assert "Ningún armado" in r.advertencias[1] and not any("aumente" in a for a in r.advertencias)
    assert r.valor.alcance == "fuera_de_alcance_viga_gran_altura" and r.valor.diseno_aplicable is None


def _viga_corta_liviana(luz_m):
    return {**VIGA, "demanda": dict(luz_libre_m=luz_m, m_neg_apoyo_kn_m=40, m_pos_apoyo_kn_m=0, m_pos_vano_kn_m=30,
                                    v_max_kn=40, v_gravedad_kn=40, w_gravedad_kn_m=20, v_centro_kn=20)}


def test_viga_gran_altura_con_demanda_liviana_tampoco_da_armado_1051():
    """#1051: con ℓn ≤ 4h, aun con demandas que una viga ordinaria resolvería, ningún armado pasa (la verificación
    geométrica «No es viga de gran altura», C.10.7.1, los descarta) y el diseño no se declara aplicable."""
    r = viga_contrato(SolicitudVigaConcreto(**_viga_corta_liviana(2.0)))   # ℓn = 4h exacto
    assert r.valor.factible is False and r.valor.armados == []
    assert r.valor.alcance == "fuera_de_alcance_viga_gran_altura"
    assert r.valor.diseno_aplicable is None and r.en_borde_dominio
    assert "gran altura" in r.advertencias[0]


def test_viga_justo_sobre_4h_usa_metodo_ordinario_1051():
    r = viga_contrato(SolicitudVigaConcreto(**_viga_corta_liviana(2.01)))
    assert r.valor.alcance == "metodo_ordinario" and r.valor.diseno_aplicable is r.valor.factible is True
    assert not any("gran altura" in a for a in r.advertencias)
    assert any("C.10.7.1 b" in x for x in r.supuestos)                       # cargas concentradas: limitación declarada


def test_viga_ordinaria_sin_armado_diseno_no_aplicable_es_false():
    r = viga_contrato(SolicitudVigaConcreto(**{**VIGA, "b_mm": 200, "h_mm": 300}))
    assert r.valor.alcance == "metodo_ordinario"
    assert r.valor.factible is False and r.valor.diseno_aplicable is False
    assert any("aumente b o h" in a for a in r.advertencias)


def test_des_sin_nudo_se_rechaza():
    with pytest.raises(ValidationError, match="C.21.6.2.2"):
        SolicitudColumnaConcreto(**{**COLUMNA, "nivel": "DES"})
    with pytest.raises(ValidationError, match="uno por combinación"):
        SolicitudColumnaConcreto(**{**COLUMNA, "nivel": "DES",
                            "nudo": dict(interior=True, suma_mnb_kn_m=200, pu_columna_superior_kn=[1.0])})


@pytest.mark.parametrize("cambio", [
    {"materiales": {**MAT, "fc_mpa": 10}}, {"materiales": {**MAT, "fy_mpa": 900}}, {"nivel": "ALTO"},
    {"recubrimiento_mm": 5}, {"campo_nuevo": 1},
])
def test_entradas_fuera_de_rango(cambio):
    with pytest.raises(ValidationError):
        SolicitudVigaConcreto(**{**VIGA, **cambio})


def test_materiales_sin_valores_por_defecto():
    sin = {k: v for k, v in VIGA.items() if k != "materiales"}
    with pytest.raises(ValidationError):
        SolicitudVigaConcreto(**sin)


def test_salida_tipada_rechaza_claves_no_declaradas():
    d = viga_contrato(SolicitudVigaConcreto(**VIGA)).model_dump()
    d["valor"]["armados"][0]["campo_nuevo"] = 1
    with pytest.raises(ValidationError):
        sal.ResultadoVigaConcreto.model_validate(d)
    d = columna_contrato(SolicitudColumnaConcreto(**COLUMNA)).model_dump()
    d["valor"]["campo_nuevo"] = 1
    with pytest.raises(ValidationError):
        sal.ResultadoColumnaConcreto.model_validate(d)


def test_demanda_columna_separa_combinaciones_con_sismo():
    s = SolicitudColumnaConcreto(**{**COLUMNA, "nivel": "DES", "nudo": dict(interior=False, suma_mnb_kn_m=150)})
    dem = demanda_columna(s)
    assert np.array_equal(dem.P_sismo, np.array([700.0, 500.0]))
    assert dem.nudos[0][0] is False and np.array_equal(dem.nudos[0][1], dem.P_sismo) and dem.nudos[0][2] is None


def test_fyt_tope_c_21_1_5_4():
    """C.21.1.5.4: el fyt de confinamiento no pasa de 700 MPa; el contrato es más estricto (≤ 550). #473."""
    from src.contrato_elementos import MaterialesConcreto
    assert MaterialesConcreto(fc_mpa=28, fy_mpa=420, fyt_mpa=550).fyt_mpa == 550
    for fyt in (551, 700, 701):
        with pytest.raises(ValidationError):
            MaterialesConcreto(fc_mpa=28, fy_mpa=420, fyt_mpa=fyt)
