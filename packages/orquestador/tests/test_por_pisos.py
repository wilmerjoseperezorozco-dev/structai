import itertools
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from src import diseno_integral as di
from src import diseno_por_pisos as pp
from src import diseno_portico as dp
from src.diseno_portico import ProyectoPortico
from src.diseno_inverso import FC_MPA_POR_CALIDAD

COLS, BASES, ALTS = (450, 550, 650), (250.0, 300.0), (600.0, 800.0)


def proyecto(pisos=3, **kw):
    base = dict(luces_m=(6.0, 6.0), alturas_piso_m=(3.2,) + (3.0,) * (pisos - 1), carga_muerta_kn_m=22.0, carga_viva_kn_m=8.0,
                municipio="Pereira", departamento="Risaralda", perfil_suelo="D", capacidad="DES")
    base.update(kw)
    return ProyectoPortico(**base)


def contexto(p):
    cap, info = dp._capacidad(p)
    ctx = dp._ctx_sismico(p, cap, info)
    mat = di._viga.Materiales(fc=FC_MPA_POR_CALIDAD[p.calidad_concreto], fy=p.fy_mpa, fyt=p.fy_mpa)
    return cap, ctx, mat


def test_pesos_por_piso_coinciden_con_el_calculo_uniforme():
    p = proyecto()
    sec = pp.Seccion(500.0, 300.0, 700.0)
    nx = 3
    ref = dp._sp.pesos_nivel_kn(p.luces_m, p.alturas_piso_m, nx, p.carga_muerta_kn_m, (500.0, 500.0), 300.0, 700.0)
    assert np.allclose(pp._pesos(p, (sec,) * 3, nx), ref, rtol=1e-12)


def test_deriva_del_porticos_uniforme_coincide_con_el_nucleo_vectorizado():
    p = proyecto()
    cap, ctx, mat = contexto(p)
    sec = pp.Seccion(550.0, 250.0, 700.0)
    ev = pp.evaluar_asignacion(p, (sec,) * 3, cap, ctx, mat)
    pc = p.__class__(**{**p.__dict__, "columna_mm": (550.0, 550.0)})
    lote = dp._lote_vectorizado(pc, ctx, np.array([250.0]), np.array([700.0]))[0]
    assert max(x.deriva for x in ev.pisos) == pytest.approx(float(lote.deriva_max[0]), rel=1e-9)


def test_diseno_por_piso_no_cuesta_mas_que_el_uniforme_del_integral():
    p = proyecto()
    cap, ctx, mat = contexto(p)
    sec = pp.Seccion(550.0, 250.0, 800.0)
    ev = pp.evaluar_asignacion(p, (sec,) * 3, cap, ctx, mat)
    ref = di.diseno_integral(p, grilla=((250.0,), (800.0,)), columnas_mm=(550,)).optimo
    if ref is None or not ev.factible:
        pytest.skip("sección no factible en este caso")
    assert ev.costo <= ref.costo_directo * (1 + 1e-9)


def test_columnas_muy_pequenas_se_reportan_con_motivo():
    p = proyecto()
    cap, ctx, mat = contexto(p)
    ev = pp.evaluar_asignacion(p, (pp.Seccion(250.0, 250.0, 500.0),) * 3, cap, ctx, mat)
    assert not ev.factible and any(x.motivo for x in ev.pisos) or not ev.deriva_ok


def test_milp_unitario_elige_lo_mas_barato_y_respeta_columna_no_creciente():
    secs = [pp.Seccion(500.0, 250.0, 600.0), pp.Seccion(600.0, 250.0, 600.0)]
    costos = [[10.0, 12.0], [9.0, 8.0], [7.0, 6.0]]            # la columna grande abarata los pisos 2 y 3
    perm = [[True, True]] * 3
    sel, obj = pp._resolver_milp(costos, perm, secs, 3, None, None, True, [])
    # no creciente hacia arriba: si el piso 1 es 500 los demás deben ser 500; si es 600, cualquiera
    mejor = min(itertools.product(range(2), repeat=3),
                key=lambda a: sum(costos[j][s] for j, s in enumerate(a)) if all(secs[a[j]].c >= secs[a[j + 1]].c for j in range(2)) else 1e9)
    assert tuple(sel) == mejor and obj == pytest.approx(sum(costos[j][s] for j, s in enumerate(mejor)))


def test_milp_unitario_tope_de_secciones_distintas_y_cortes():
    secs = [pp.Seccion(500.0, 250.0, 600.0), pp.Seccion(500.0, 300.0, 700.0), pp.Seccion(500.0, 350.0, 800.0)]
    costos = [[5.0, 9.0, 9.0], [9.0, 5.0, 9.0], [9.0, 9.0, 5.0]]
    perm = [[True] * 3] * 3
    libre, _ = pp._resolver_milp(costos, perm, secs, 3, None, None, True, [])
    assert libre == [0, 1, 2]
    una, obj = pp._resolver_milp(costos, perm, secs, 3, None, 1, True, [])
    assert len(set(una)) == 1 and obj == pytest.approx(23.0)
    otra, _ = pp._resolver_milp(costos, perm, secs, 3, None, None, True, [(0, 1, 2)])
    assert otra != [0, 1, 2]


@pytest.fixture(scope="module")
def informe():
    return pp.diseno_por_pisos(proyecto(), columnas_mm=COLS, bases_mm=BASES, alturas_mm=ALTS)


def test_resultado_verificado_cumple_todo_y_no_supera_al_uniforme(informe):
    o, u = informe.optimo, informe.uniforme
    assert o is not None and o.factible and u is not None
    assert o.costo <= u.costo * (1 + 1e-9) and informe.ahorro_pct >= -1e-9
    for x in o.pisos:
        assert x.viga.cumple and x.columna.cumple and x.deriva <= dp.DERIVA_MAX
        assert x.seccion.c >= o.pisos[min(x.piso + 1, len(o.pisos) - 1)].seccion.c        # columna no crece hacia arriba


def test_contra_fuerza_bruta_la_brecha_es_pequena_y_nunca_negativa(informe):
    p = proyecto()
    cap, ctx, mat = contexto(p)
    secs = [pp.Seccion(float(c), b, h) for c in COLS for b in BASES for h in ALTS]
    mejor = math.inf
    for a in itertools.product(secs, repeat=3):
        if not all(a[j].c >= a[j + 1].c for j in range(2)):
            continue
        ev = pp.evaluar_asignacion(p, a, cap, ctx, mat)
        if ev.factible:
            mejor = min(mejor, ev.costo)
    assert informe.optimo.costo >= mejor - 1e-6               # nunca "mejor" que el verdadero mínimo
    # heurística con verificación exacta: no se afirma el óptimo global; brecha medida frente a la fuerza bruta ≤ 2 %
    assert informe.optimo.costo <= mejor * 1.02


def test_topes_de_secciones_distintas_se_respetan():
    r = pp.diseno_por_pisos(proyecto(), columnas_mm=COLS, bases_mm=BASES, alturas_mm=ALTS, max_columnas_distintas=1)
    if r.optimo is not None:
        assert len({x.seccion.c for x in r.optimo.pisos}) == 1


def test_error_con_calidad_no_soportada():
    with pytest.raises(ValueError):
        pp.diseno_por_pisos(proyecto(calidad_concreto="9999"), columnas_mm=COLS)


def test_analisis_solo_lateral_da_las_mismas_derivas_y_fuerzas_que_el_completo():
    """#1268: la linealización resuelve solo E; las derivas y las fuerzas sísmicas no dependen de D ni de L."""
    p = proyecto(pisos=4)
    _cap, ctx, _mat = contexto(p)
    asign = (pp.Seccion(650.0, 300.0, 800.0), pp.Seccion(550.0, 300.0, 600.0),
             pp.Seccion(550.0, 250.0, 600.0), pp.Seccion(450.0, 250.0, 600.0))
    completo = pp._analizar_asignacion(p, asign, ctx)
    lateral = pp._analizar_asignacion(p, asign, ctx, solo_lateral=True)
    assert set(lateral["res"]) == {"E"} and set(completo["res"]) == {"D", "L", "E"}
    assert lateral["fe"] == completo["fe"]
    assert np.allclose(lateral["derivas"], completo["derivas"], rtol=1e-12, atol=0.0)
    assert np.allclose(lateral["ux"], completo["ux"], rtol=1e-12, atol=0.0)


def test_solo_lateral_sin_sismo_conserva_los_casos_de_gravedad():
    """Sin fuerzas laterales no hay caso E: el atajo no aplica y se resuelven D y L como siempre."""
    p = proyecto(pisos=2, municipio=None, departamento=None, perfil_suelo=None, capacidad="DMI")
    sec = pp.Seccion(450.0, 250.0, 600.0)
    a = pp._analizar_asignacion(p, (sec, sec), None, solo_lateral=True)
    assert set(a["res"]) == {"D", "L"}


def test_mismo_presupuesto_misma_asignacion_aunque_cambie_el_reloj():
    """#1268: con presupuesto de trabajo, un reloj holgado o ajustado no cambia el resultado mientras no actúe el freno."""
    p = proyecto(pisos=3)
    kw = dict(columnas_mm=COLS, bases_mm=BASES, alturas_mm=ALTS, presupuesto_trabajo=600)
    a = pp.diseno_por_pisos(p, limite_tiempo_s=1e6, **kw)
    b = pp.diseno_por_pisos(p, limite_tiempo_s=5e5, **kw)
    assert a.diagnostico["trabajo_usado"] == b.diagnostico["trabajo_usado"] <= 600
    assert (a.optimo.asignacion if a.optimo else None) == (b.optimo.asignacion if b.optimo else None)


def test_bodega_y_peso_de_la_base_en_el_diseno_por_pisos_1352():
    """Un depósito suma 0,25·L al peso de cada nivel, igual que la ruta uniforme, y Vs usa la masa total (A.4.3)."""
    p = proyecto(deposito_o_bodega=True)
    sec = pp.Seccion(500.0, 300.0, 700.0)
    ref = dp._sp.pesos_nivel_kn(p.luces_m, p.alturas_piso_m, 3, p.carga_muerta_kn_m, (500.0, 500.0), 300.0, 700.0, 2.0)
    assert np.allclose(pp._pesos(p, (sec,) * 3, 3), ref, rtol=1e-12)
    cap, ctx, mat = contexto(p)
    pc = p.__class__(**{**p.__dict__, "columna_mm": (500.0, 500.0)})
    uniforme, _ = dp._basal_escalar(pc, ctx, 300.0, 700.0)
    r = pp._analizar_asignacion(p, (sec,) * 3, ctx)
    cbz = next(x for x in r if hasattr(x, "peso_total_kn")) if isinstance(r, tuple) else r["cbz"]
    assert cbz.peso_total_kn == pytest.approx(uniforme.peso_total_kn) and cbz.vs_kn == pytest.approx(uniforme.vs_kn)


# --------------------------------------------------------------------- #1574: la búsqueda perdía diseños que cumplen
def _caso_1574(luces, alturas, D, L, ciudad, depto, suelo):
    return ProyectoPortico(luces_m=luces, alturas_piso_m=alturas, carga_muerta_kn_m=D, carga_viva_kn_m=L, municipio=ciudad,
                           departamento=depto, perfil_suelo=suelo, capacidad="DES", calidad_concreto="4000")


@pytest.mark.parametrize("caso,antes,tope", [
    (_caso_1574((6.3, 7.2, 4.9, 5.3), (3.2, 3.0, 3.0, 3.0, 3.0), 23.1, 9.3, "Cali", "Valle del Cauca", "D"), 111.68e6, 0.85),
    (_caso_1574((4.7, 5.8, 5.1), (4.0, 3.0, 3.0), 19.2, 5.0, "Cali", "Valle del Cauca", "C"), 32.46e6, 0.96),
])
def test_1574_una_seccion_que_falla_con_unos_vecinos_no_queda_vetada(monkeypatch, caso, antes, tope):
    """`antes` se midió con los precios de entonces: los dos costos se comparan con esos mismos precios (#528)."""
    from motor_apu import cantidades
    monkeypatch.setattr(cantidades, "DESENC_KG", 16_000)
    for tabla, valores in ((cantidades.S, {"OFICIAL": 72_000, "AYUDANTE": 48_000}),):
        for clave, valor in valores.items():
            monkeypatch.setitem(tabla, clave, valor)
    r = pp.diseno_por_pisos(caso, presupuesto_trabajo=2000, limite_tiempo_s=1e6)
    assert r.optimo.factible and r.optimo.costo <= tope * antes
    assert r.diagnostico["busqueda_completa"] is False              # la deriva linealizada descartó opciones: no se declara completa


def test_1574_halla_diseno_aunque_ningun_uniforme_cumpla():
    p = _caso_1574((4.8, 6.7, 6.1), (4.0,) + (3.0,) * 7, 21.6, 6.3, "Pereira", "Risaralda", "C")
    r = pp.diseno_por_pisos(p, presupuesto_trabajo=2000, limite_tiempo_s=1e6)
    assert r.uniforme is None and r.optimo is not None and r.optimo.factible
    assert max(x.deriva for x in r.optimo.pisos) <= dp.DERIVA_MAX and r.diagnostico["trabajo_usado"] <= 2000


def test_1574_la_linealizacion_es_exacta_para_un_cambio_y_la_correccion_para_lo_medido():
    p = proyecto(pisos=3)
    _cap, ctx, _mat = contexto(p)
    secs = [pp.Seccion(500.0, 250.0, 600.0), pp.Seccion(600.0, 300.0, 700.0), pp.Seccion(700.0, 300.0, 800.0)]
    ref = (secs[1],) * 3
    base, cambio = pp._linealizar(p, ctx, secs, ref)
    medir = lambda a: np.array(pp._analizar_asignacion(p, a, ctx, solo_lateral=True)["derivas"])
    assert np.allclose(base + cambio[:, 1, 2], medir((secs[1], secs[2], secs[1])), rtol=1e-12)
    assert abs(cambio[0, 1, 2]) > 1e-6                              # cambiar el piso 2 sí altera la deriva del piso 1
    sel, asign = (2, 1, 0), (secs[2], secs[1], secs[0])
    pp._corregir(base, cambio, ref, secs, sel, medir(asign))
    assert np.allclose(base + cambio[:, 0, 2] + cambio[:, 2, 0], medir(asign), rtol=1e-12)


@pytest.mark.parametrize("ciudad,depto", [("Pereira", "Risaralda"), ("Cali", "Valle del Cauca")])
def test_1574_contra_enumeracion_exacta(ciudad, depto):
    """R21: 405 asignaciones de 4 pisos evaluadas una a una."""
    p = _caso_1574((5.0, 6.0), (3.4, 3.0, 3.0, 3.0), 20.0, 8.0, ciudad, depto, "D")
    C, B, H = (500, 700), (300.0,), (500.0, 600.0, 700.0)
    cap, ctx, mat = contexto(p)
    secs = [pp.Seccion(float(c), b, h) for c in C for b in B for h in H]
    exacto = min((e.costo for a in itertools.product(secs, repeat=4) if all(a[j].c >= a[j + 1].c for j in range(3))
                  for e in [pp.evaluar_asignacion(p, a, cap, ctx, mat, descartar_por_deriva=True)] if e.factible), default=math.inf)
    r = pp.diseno_por_pisos(p, columnas_mm=C, bases_mm=B, alturas_mm=H, presupuesto_trabajo=2000)
    hallado = r.optimo.costo if r.optimo else math.inf
    assert hallado == exacto or exacto - 1e-6 <= hallado <= exacto * 1.01
