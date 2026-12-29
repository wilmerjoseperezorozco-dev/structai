"""Pruebas del avalúo de cargas (#444). Criterios preregistrados en el issue antes de implementar.

γ concreto reforzado = 2 400 × 9,8 / 1 000 = 23,52 kN/m³.

Caso A (losa maciza + mínimos alternativos): h = 120 mm → 0,12 × 23,52 = 2,8224. Residencial con fachada y
particiones de mampostería (Tabla B.3.4.3-1): 3,0 + 1,6. D = 7,4224. L = 1,8 (cuartos privados).
1,4D = 10,39136; 1,2D + 1,6L = 8,90688 + 2,88 = 11,78688 → gobierna 1,2D+1,6L. D + L = 9,2224.

Caso B (aligerada en una dirección + detallado): loseta 50, nervio 300 × 100 cada 600 → t_eq = 50 + 300·100/600 =
100 mm → 2,352; aligerante 0,30 → 2,652. Cielo raso pañete 0,25; baldosa 20 mm sobre 25 mm de mortero 1,10;
relleno de concreto con piedra 40 mm × 0,025 = 1,00. Sobre 100 m²: bloque de arcilla pañetado 150 mm (2,50) ×
30 m × 2,4 m = 180 kN → 1,80; ventanas 0,45 × 10 × 1,2 = 5,4 kN → 0,054; enchape cerámico 10 mm (0,15) × 8 × 2,4
= 2,88 kN → 0,0288. D = 6,8848. Oficinas: L = 2,0; Aᵢ = 144 m², un piso: 0,25 + 4,6/12 = 0,633333 → 1,266667.

Caso C (reticular): loseta 50, nervio 250 × 120 cada 800 → 50 + 250·120·(1600 − 120)/800² = 119,375 mm → 2,8077.

Reducción: L₀ = 2,0, Aᵢ = 288 m², dos pisos → 0,25 + 4,6/√288 = 0,521058 → 1,042117. Aᵢ = 1 000 m²: factor de la
ecuación 0,395464 → un piso rige 0,5 (1,0); tres pisos rige 0,4 (0,8).
B.4.5.2 con n = 12: pisos 12 a 8 → 1,0; 7 → 0,9; 6 → 0,8; 5 → 0,7; 4 → 0,6; 3 a 1 → 0,5.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import SolicitudAvaluo, avaluo, carga_viva_cubierta, catalogo, coeficientes_por_pisos, reduccion_por_area
from src import tablas as T

TOL = 0.005  # 0,5 % (preregistrado)


def _cerca(a, b):
    return math.isclose(a, b, rel_tol=TOL, abs_tol=1e-9)


CASO_A = dict(losa=dict(tipo="maciza", espesor_mm=120),
              no_estructurales=dict(modo="minimos_alternativos", ocupacion="residencial.fachada_particiones_mamposteria",
                                    altura_entre_pisos_m=2.6),
              uso="residencial.cuartos_privados_y_corredores")

CASO_B = dict(
    losa=dict(tipo="aligerada", direcciones=1, loseta_superior_mm=50, alto_nervio_mm=300, ancho_nervio_mm=100,
              separacion_nervios_mm=600, aligerante_kn_m2=0.30, fuente_aligerante="catálogo de casetón (caso de prueba)"),
    elementos=[dict(componente="cielo_raso.panete_yeso_o_concreto"),
               dict(componente="piso.baldosa_ceramica_20mm_mortero_25mm"),
               dict(componente="relleno.concreto_piedra", espesor_mm=40)],
    no_estructurales=dict(modo="detallado", area_planta_m2=100, verticales=[
        dict(componente="muro.bloque_arcilla_panetado_ambas_caras", espesor_mm=150, longitud_m=30, altura_m=2.4),
        dict(componente="ventana.vidrio_entramado_marco", longitud_m=10, altura_m=1.2),
        dict(componente="enchape.ceramico", espesor_mm=10, longitud_m=8, altura_m=2.4)]),
    uso="oficinas.oficinas", reduccion=dict(area_influencia_m2=144, pisos_soportados=1))


def _v(cuerpo):
    return avaluo(SolicitudAvaluo(**cuerpo)).valor


def test_gamma_concreto():
    from src import GAMMA_CONCRETO_KN_M3
    assert _cerca(GAMMA_CONCRETO_KN_M3, 23.52)


def test_caso_a_maciza_minimos_alternativos():
    v = _v(CASO_A)
    assert _cerca(v.peso_propio_losa_kn_m2, 2.8224)
    assert _cerca(v.carga_muerta_kn_m2, 7.4224) and _cerca(v.sobreimpuesta_kn_m2, 4.6)
    assert v.carga_viva_kn_m2 == 1.8
    c = v.combinaciones
    assert _cerca(c.u_1_4d_kn_m2, 10.39136) and _cerca(c.u_1_2d_1_6l_kn_m2, 11.78688)
    assert _cerca(c.servicio_d_mas_l_kn_m2, 9.2224) and c.gobierna == "1.2D+1.6L"


def test_caso_b_aligerada_detallado_y_reduccion():
    r = avaluo(SolicitudAvaluo(**CASO_B))
    v = r.valor
    assert _cerca(v.peso_propio_losa_kn_m2, 2.652)
    assert _cerca(v.carga_muerta_kn_m2, 6.8848)
    por_ref = {p.referencia: p.carga_kn_m2 for p in v.partidas_muerta}
    assert _cerca(por_ref["NSR-10 Tabla B.3.4.2-4"], 1.80)
    assert _cerca(por_ref["NSR-10 Tabla B.3.4.2-5"], 0.054)
    assert _cerca(por_ref["NSR-10 Tabla B.3.4.2-3"], 0.0288)
    assert v.reduccion.aplica and _cerca(v.reduccion.carga_kn_m2, 1.266667)
    assert r.en_borde_dominio  # el aligerante es declarado


def test_caso_c_reticular():
    v = _v(dict(losa=dict(tipo="aligerada", direcciones=2, loseta_superior_mm=50, alto_nervio_mm=250,
                          ancho_nervio_mm=120, separacion_nervios_mm=800, aligerante_kn_m2=0,
                          fuente_aligerante="casetón recuperable"), uso="oficinas.oficinas"))
    assert _cerca(v.peso_propio_losa_kn_m2, 119.375 / 1000 * 23.52)
    assert len(v.partidas_muerta) == 1  # aligerante 0 no aparece


@pytest.mark.parametrize("l0,area,pisos,aplica,esperado", [
    (2.0, 288, 2, True, 1.042117), (2.0, 1000, 1, True, 1.0), (2.0, 1000, 3, True, 0.8),
    (1.8, 1000, 1, False, 1.8), (3.0, 1000, 1, False, 3.0), (2.0, 30, 1, False, 2.0),
])
def test_reduccion_por_area(l0, area, pisos, aplica, esperado):
    r = reduccion_por_area(l0, area, pisos)
    assert r.aplica is aplica and _cerca(r.carga_kn_m2, esperado)


def test_coeficientes_por_pisos():
    r = {c.piso: c.r for c in coeficientes_por_pisos(12)}
    assert [r[i] for i in range(12, 0, -1)] == [1, 1, 1, 1, 1, 0.9, 0.8, 0.7, 0.6, 0.5, 0.5, 0.5]
    with pytest.raises(ValueError):
        coeficientes_por_pisos(4)


def test_cubierta():
    assert carga_viva_cubierta("azotea_o_terraza", ["residencial.cuartos_privados_y_corredores",
                                                    "comercio.minorista"]) == 5.0
    assert carga_viva_cubierta("inclinada_mas_15_grados_liviana", ["oficinas.oficinas"]) == 0.35
    v = _v({**CASO_A, "cubierta": dict(tipo="jardin_o_reuniones", usos_resto_edificacion=["oficinas.oficinas"]),
            "pisos_edificio": 6})
    assert v.carga_viva_cubierta_kn_m2 == 5.0 and len(v.coeficientes_reduccion_pisos) == 6


def test_nota_1_tambien_en_jardin_o_reuniones():
    """#796: los 5,0 kN/m² de la tabla son un piso; manda la mayor viva usada en el resto (12,0 en almacenamiento pesado)."""
    jardin = "jardin_o_reuniones"
    assert carga_viva_cubierta(jardin, ["almacenamiento.pesado"]) == 12.0
    assert carga_viva_cubierta(jardin, ["oficinas.oficinas"]) == 5.0
    assert carga_viva_cubierta(jardin, ["oficinas.oficinas"], cargas_usadas=(7.5,)) == 7.5     # carga adoptada, no la mínima
    assert carga_viva_cubierta(jardin, ["oficinas.oficinas", "almacenamiento.pesado"]) == 12.0
    for liviana, w in (("inclinada_mas_15_grados_liviana", 0.35), ("inclinada_hasta_15_grados_liviana", 0.50)):
        assert carga_viva_cubierta(liviana, ["almacenamiento.pesado"]) == w                    # excepción física de su fila
    v = _v({**CASO_A, "carga_viva_esperada_kn_m2": 9.0,
            "cubierta": dict(tipo=jardin, usos_resto_edificacion=["oficinas.oficinas"])})
    assert v.carga_viva_cubierta_kn_m2 == 9.0


def test_gobierna_1_4d_con_carga_muerta_alta():
    v = _v(dict(losa=dict(tipo="declarada", peso_kn_m2=15, fuente="caso de prueba"),
                uso="residencial.cuartos_privados_y_corredores"))
    assert v.combinaciones.gobierna == "1.4D"


def test_carga_viva_esperada_no_baja_del_minimo():
    r = avaluo(SolicitudAvaluo(**{**CASO_A, "carga_viva_esperada_kn_m2": 1.0}))
    assert r.valor.carga_viva_kn_m2 == 1.8 and any("rige el mínimo" in a for a in r.advertencias)
    assert _v({**CASO_A, "carga_viva_esperada_kn_m2": 2.5}).carga_viva_kn_m2 == 2.5


@pytest.mark.parametrize("cambio,mensaje", [
    ({"no_estructurales": dict(modo="minimos_alternativos", ocupacion="oficinas.particiones_fijas_mamposteria",
                               altura_entre_pisos_m=3.0)}, "menor de 3 m"),
    ({"no_estructurales": dict(modo="detallado", area_planta_m2=50, verticales=[
        dict(componente="muro.bloque_arcilla_sin_panetar", espesor_mm=175, longitud_m=5, altura_m=2.4)])}, "175"),
    ({"no_estructurales": dict(modo="detallado", area_planta_m2=50, verticales=[
        dict(componente="muro.bloque_arcilla_sin_panetar", espesor_mm=150, longitud_m=5, altura_m=2.4, caras=2)])},
     "caras"),
    ({"elementos": [dict(componente="relleno.arena")]}, "espesor_mm"),
    ({"elementos": [dict(componente="piso.terrazzo_40mm_sobre_losa", espesor_mm=40)]}, "no lleva espesor_mm"),
    ({"elementos": [dict(componente="cubierta.asbesto_cemento")]}, "no reconocido"),
    ({"uso": "vivienda"}, "no reconocido"),
])
def test_rechazos_citan_la_norma(cambio, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        avaluo(SolicitudAvaluo(**{**CASO_A, **cambio}))


def test_validacion_de_entrada():
    with pytest.raises(ValidationError):
        SolicitudAvaluo(**{**CASO_B, "losa": {**CASO_B["losa"], "ancho_nervio_mm": 600}})
    with pytest.raises(ValidationError):
        SolicitudAvaluo(**{**CASO_A, "campo_nuevo": 1})


def test_en_borde_cuenta_geometria_y_muros_1634():
    base = avaluo(SolicitudAvaluo(**CASO_A))
    sin = avaluo(SolicitudAvaluo(**{k: v for k, v in CASO_A.items() if k != "no_estructurales"}))
    assert not base.en_borde_dominio and sin.en_borde_dominio
    mala = avaluo(SolicitudAvaluo(**{**CASO_B, "losa": {**CASO_B["losa"], "loseta_superior_mm": 30}}))
    assert mala.en_borde_dominio and any("geometría no cumple" in a for a in mala.advertencias)


def test_avisos():
    r = avaluo(SolicitudAvaluo(losa=dict(tipo="maciza", espesor_mm=100), uso="oficinas.oficinas"))
    assert any("B.3.4.2" in a for a in r.advertencias) and r.en_borde_dominio      # sin muros el avalúo está incompleto (#1634)
    r = avaluo(SolicitudAvaluo(**{**CASO_A, "elementos": [dict(componente="piso.baldosa_mortero_25mm")]}))
    assert any("dos veces" in a for a in r.advertencias)


def test_propiedades_reduccion_aleatoria():
    rnd = random.Random(444)
    for _ in range(2000):
        l0 = rnd.uniform(0.5, 12)
        area, pisos = rnd.uniform(1, 5000), rnd.randint(1, 40)
        r = reduccion_por_area(l0, area, pisos)
        tope = 0.5 if pisos == 1 else 0.4
        assert r.carga_kn_m2 <= l0 + 1e-6
        assert r.carga_kn_m2 >= tope * l0 - 1e-6  # la salida se redondea a 6 decimales
        if area < 35 or not (1.8 < l0 < 3.0):
            assert not r.aplica and r.carga_kn_m2 == l0


def test_propiedad_cubierta_accesible_no_menor_que_el_resto():
    usos = list(T.CARGA_VIVA)
    rnd = random.Random(7)
    for _ in range(200):
        resto = rnd.sample(usos, rnd.randint(1, 4))
        assert carga_viva_cubierta("azotea_o_terraza", resto) == max(T.CARGA_VIVA[u] for u in resto)


def test_sin_asbesto_en_las_tablas():
    assert not any("asbesto" in k for k in list(T.ELEMENTOS_HORIZONTALES) + list(T.ELEMENTOS_VERTICALES))


def test_catalogo_cubre_todas_las_tablas():
    c = catalogo()
    assert set(c.elementos_horizontales) == set(T.ELEMENTOS_HORIZONTALES)
    assert set(T.MUROS_POR_ESPESOR) <= set(c.elementos_verticales)
    assert c.cubiertas["azotea_o_terraza"].valor is None
    assert len(c.usos_carga_viva) == 32 and len(c.minimos_alternativos) == 13


def test_l2c04_azotea_toma_la_carga_viva_usada_no_solo_el_minimo():
    # L2c-04 (#559), Tabla B.4.2.1-2 Nota 1 (pág. 235): la azotea no baja del máximo de las cargas vivas USADAS.
    # Oficina con carga esperada de 4 kN/m² (mínimo de tabla 2) → la azotea es 4, no 2.
    v = _v({**CASO_A, "uso": "oficinas.oficinas", "carga_viva_esperada_kn_m2": 4.0,
            "cubierta": dict(tipo="azotea_o_terraza", usos_resto_edificacion=["oficinas.oficinas"])})
    assert v.carga_viva_kn_m2 == 4.0 and v.carga_viva_cubierta_kn_m2 == 4.0


def test_l2c09_cubierta_liviana_exige_material_y_declaracion():
    from pydantic import ValidationError
    base = {**CASO_A, "cubierta": dict(tipo="inclinada_mas_15_grados_liviana", usos_resto_edificacion=["oficinas.oficinas"])}
    with pytest.raises(ValidationError, match="imposibilidad"):
        SolicitudAvaluo(**base)
    with pytest.raises(ValidationError, match="imposibilidad"):
        SolicitudAvaluo(**{**base, "cubierta": {**base["cubierta"], "estructura": "otra", "imposibilidad_fisica_declarada": True}})
    ok = {**base, "cubierta": {**base["cubierta"], "estructura": "madera", "imposibilidad_fisica_declarada": True}}
    assert _v(ok).carga_viva_cubierta_kn_m2 == 0.35


def test_aligerada_fuera_de_c_8_13_avisa_sin_cambiar_el_peso():
    base = dict(tipo="aligerada", direcciones=1, loseta_superior_mm=50, alto_nervio_mm=250, ancho_nervio_mm=120, separacion_nervios_mm=600,
                aligerante_kn_m2=0, fuente_aligerante="casetón recuperable")
    avisos = lambda **c: [a for a in avaluo(SolicitudAvaluo(losa={**base, **c}, uso="oficinas.oficinas")).advertencias if "geometría" in a]  # noqa: E731
    assert avisos() == []
    for cambio, art in (({"ancho_nervio_mm": 80}, "C.8.13.2"), ({"alto_nervio_mm": 650}, "C.8.13.2"), ({"separacion_nervios_mm": 800}, "C.8.13.3"),
                        ({"loseta_superior_mm": 40}, "C.21.11.6"), ({"direcciones": 2, "separacion_nervios_mm": 900}, "C.8.13.6.1")):
        a = avisos(**cambio)
        assert len(a) == 1 and art in a[0], (cambio, a)
