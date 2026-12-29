"""El peso propio de las columnas llega a la base en los tres análisis del pórtico plano, y el diagnóstico de abstención cierra
su lazo: la sección que sugiere se vuelve a evaluar con el pórtico completo."""
import os
import re
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import contrato_por_pisos as cpp  # noqa: E402
from src import diseno_por_pisos as pp  # noqa: E402
from src import diseno_portico as _dp  # noqa: E402
from src import remediacion as rem  # noqa: E402

GAMMA = _dp.PESO_UNIT_KN_M3


def _proyecto(n=3, **kw):
    s = cpp.SolicitudPorPisos(**{**dict(luces_m=[6.0, 5.0], alturas_piso_m=[3.5] + [3.0] * (n - 1), columnas_mm=[500.0], bases_mm=[300.0],
                                        alturas_viga_mm=[500.0], carga_muerta_kn_m=22.0, carga_viva_kn_m=8.0, calidad_concreto="4000",
                                        capacidad="DES", perfil_suelo="D", departamento="Risaralda", municipio="Pereira"), **kw})
    return s, cpp.proyecto_por_pisos(s)


def test_las_reacciones_de_la_carga_muerta_suman_todo_el_peso_del_portico():
    """Equilibrio a mano: ΣR = Σ (D + peso de la viga)·luz + Σ peso de las columnas, con sección distinta en cada piso."""
    _s, p = _proyecto()
    asign = (pp.Seccion(600.0, 300.0, 600.0), pp.Seccion(500.0, 300.0, 500.0), pp.Seccion(400.0, 300.0, 500.0))
    r = pp._analizar_asignacion(p, asign, None)["res"]["D"].reacciones
    vigas = sum((22.0 + GAMMA * 0.30 * h) * 11.0 for h in (0.6, 0.5, 0.5))
    columnas = 3 * GAMMA * (0.6**2 * 3.5 + 0.5**2 * 3.0 + 0.4**2 * 3.0)
    assert sum(v[1] for v in r.values()) == pytest.approx(vigas + columnas, rel=1e-9)
    assert columnas / vigas > 0.10                         # no es un detalle: más del 10 % de la carga muerta


def test_el_analisis_vectorizado_y_el_escalar_dan_la_misma_carga_axial():
    _s, p = _proyecto()
    import dataclasses
    p = dataclasses.replace(p, columna_mm=(500.0, 500.0))
    lote, *_ = _dp._lote_vectorizado(p, None, np.array([300.0]), np.array([500.0]), con_columnas=True)
    _m, _v, res, _w = _dp._analizar(p, 300.0, 500.0)
    por_pisos = pp._analizar_asignacion(p, (pp.Seccion(500.0, 300.0, 500.0),) * 3, None)["f"]
    for ic in range(9):
        assert lote.col_f[0, ic, :, 0] == pytest.approx(res["D"].f_extremos[ic], rel=1e-7, abs=1e-6)
        assert lote.col_f[0, ic, :, 0] == pytest.approx(por_pisos[ic, :, 0], rel=1e-7, abs=1e-6)


@pytest.fixture(scope="module")
def seis_pisos():
    """La malla fija no hallaba nada: manda la viga (no la columna) y el traslapo no cabe con ninguna columna."""
    s, p = _proyecto(6, calidad_concreto="3000", luces_m=[6.0] * 4, alturas_piso_m=[3.0] * 6, columnas_mm=[600.0, 700.0, 800.0], bases_mm=[300.0, 400.0],
                     alturas_viga_mm=[500.0, 600.0, 700.0])
    return p, rem.remediar_diseno(p, s.columnas_mm, s.bases_mm, s.alturas_viga_mm)


def test_el_lazo_halla_una_seccion_que_cumple_al_reevaluarla(seis_pisos):
    import dataclasses
    p, remedios = seis_pisos
    r = next(x for x in remedios if x.seccion_mm)
    assert r.verificado and "empalmes_mecanicos = true" in r.mensaje
    cap, ctx, mat = rem._contexto(p)
    c, b, h = r.seccion_mm
    asign = (pp.Seccion(c, b, h),) * 6
    assert pp.evaluar_asignacion(dataclasses.replace(p, empalme_mecanico_columnas=True), asign, cap, ctx, mat).factible
    assert not pp.evaluar_asignacion(p, asign, cap, ctx, mat).factible     # sin el empalme no cumple: el aviso es necesario


def test_el_lazo_sale_de_una_biblioteca_muy_pequena():
    """Ocho pisos con columnas de 350: hay que crecer viga y columna parejas (solo la viga se atasca en el nudo)."""
    s, p = _proyecto(8, luces_m=[6.0] * 4, alturas_piso_m=[3.0] * 8, columnas_mm=[300.0, 350.0], bases_mm=[400.0], alturas_viga_mm=[400.0, 450.0])
    c, _b, h = next(x for x in rem.remediar_diseno(p, s.columnas_mm, s.bases_mm, s.alturas_viga_mm) if x.seccion_mm).seccion_mm
    assert abs(c - h) <= 100.0


def test_ningun_mensaje_sale_con_llaves_sin_rellenar(seis_pisos):
    s, p = _proyecto(2, luces_m=[6.0, 6.0], alturas_piso_m=[3.0, 3.0], carga_muerta_kn_m=45.0, columnas_mm=[400.0])
    malla = rem.remediar_diseno(p, s.columnas_mm, s.bases_mm, s.alturas_viga_mm)
    assert any(x.seccion_mm for x in malla)
    for r in [*seis_pisos[1], *malla]:
        assert not re.search(r"[{}]", r.mensaje), r.mensaje


def test_sin_solucion_no_promete_una_sugerencia_que_no_existe():
    s, p = _proyecto(8, luces_m=[12.0] * 4, alturas_piso_m=[3.0] * 8, columnas_mm=[300.0], alturas_viga_mm=[400.0], carga_muerta_kn_m=80.0,
                     calidad_concreto="3000")
    remedios = rem.remediar_diseno(p, s.columnas_mm, s.bases_mm, s.alturas_viga_mm)
    assert remedios and not any(r.seccion_mm for r in remedios)
    assert not any(rem._VER in r.mensaje for r in remedios)
    assert any("la búsqueda no halló" in r.mensaje for r in remedios)
