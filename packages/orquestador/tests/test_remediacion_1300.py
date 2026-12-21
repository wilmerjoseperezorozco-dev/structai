"""#1300: diagnóstico accionable cuando el pórtico se abstiene, γ del nudo por geometría y despiece por etapas.

Cada remedio cerrado se coteja a mano (C.21.7.4.1, C.21.6.3.2, C.12.5); el remedio verificado se vuelve a evaluar con el
pórtico completo.
"""
import dataclasses
import importlib
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import cartilla_portico as cart  # noqa: E402
from src import diseno_portico as _dp  # noqa: E402
from src import contrato_por_pisos as cpp  # noqa: E402
from src import contrato_punta_a_punta as p2p  # noqa: E402
from src import diseno_integral as di  # noqa: E402
from src import diseno_por_pisos as pp  # noqa: E402
from src import remediacion as rem  # noqa: E402
from src.contrato_por_pisos import SolicitudPorPisos  # noqa: E402

_V = importlib.import_module("motor_concreto.viga")
_fig = importlib.import_module("motor_concreto.figuras_acero")
MAT = _V.Materiales(fc=28.0, fy=420.0, fyt=420.0)


def _proyecto(**kw):
    base = dict(luces_m=[6.0, 6.0], alturas_piso_m=[3.0, 3.0, 3.0], carga_muerta_kn_m=45.0, carga_viva_kn_m=10.0,
                calidad_concreto="4000", perfil_suelo="D", municipio="Cali", departamento="Valle del Cauca",
                columnas_mm=[450.0], bases_mm=[300.0], alturas_viga_mm=[600.0])
    s = SolicitudPorPisos(**{**base, **kw})
    return s, cpp.proyecto_por_pisos(s)


@pytest.fixture(scope="module")
def caso_nudo():
    s, p = _proyecto()
    return s, p, rem.remediar_diseno(p, s.columnas_mm, s.bases_mm, s.alturas_viga_mm)


# ------------------------------------------------------------------ γ del nudo por geometría (C.21.7.4.1)
def _viga(b=300.0):
    s, p = _proyecto()
    cap, ctx, mat = rem._contexto(p)
    asign = (pp.Seccion(450.0, 300.0, 600.0),) * 3
    dv, _ = rem._viga_mas_barata(p, asign, 0, cap, mat, pp._analizar_asignacion(p, asign, ctx))
    return dataclasses.replace(dv, b=b)


@pytest.mark.parametrize("b, gamma", [(300.0, 1.0), (337.5, 1.2), (350.0, 1.2)])
def test_gamma_del_nudo_interior_sale_de_la_geometria(b, gamma):
    """Vigas en dos caras opuestas que cubren ≥ ¾·c = 337,5 mm → γ = 1,2; si no, 1,0. φVn = 0,85·γ·√f'c·c²."""
    tipo, _conf, r = [x for x in di.chequeos_nudo_des(_viga(b), 450.0, MAT, 3.0, 3) if x[0] == "int"][0]
    assert r.gamma == gamma
    assert r.phi_vn_n == pytest.approx(0.85 * gamma * math.sqrt(28.0) * 450.0 * 450.0, rel=1e-9)


def test_nudo_exterior_no_se_confina_con_una_sola_viga():
    tipo, conf, r = [x for x in di.chequeos_nudo_des(_viga(450.0), 450.0, MAT, 3.0, 3) if x[0] == "ext"][0]
    assert conf == "otro" and r.gamma == 1.0


# ------------------------------------------------------------------ remedios cerrados del nudo
def _remedio(remedios, parametro, causa=None):
    return next(r for r in remedios if r.parametro == parametro and (causa is None or causa in r.causa))


def test_columna_minima_del_nudo_es_la_menor_que_cumple(caso_nudo):
    """La columna sugerida resuelve el nudo con la misma viga y 50 mm menos no (cota cerrada, no verificada)."""
    _s, _p, remedios = caso_nudo
    r = _remedio(remedios, "columna_mm", "cortante del nudo")
    dv = _viga()
    assert r.verificado is False and r.numeral == "C.21.7.4.1"
    assert di.nudos_des(dv, r.valor_sugerido, MAT, 3.0, 3) <= 1.0
    assert di.nudos_des(dv, r.valor_sugerido - 50.0, MAT, 3.0, 3) > 1.0


def test_fc_que_resuelve_el_nudo_a_mano(caso_nudo):
    _s, _p, remedios = caso_nudo
    r = _remedio(remedios, "fc_mpa")
    _t, _c, peor = max(di.chequeos_nudo_des(_viga(), 450.0, MAT, 3.0, 3), key=lambda x: x[2].utilizacion)
    assert r.valor_sugerido == pytest.approx(math.ceil((peor.vu_n / (0.85 * peor.gamma * peor.aj_mm2)) ** 2 * 10) / 10)
    assert "4000 psi" in r.mensaje                               # pasa la mayor calidad que acepta la solicitud


def test_ancho_de_viga_para_gamma_1_2(caso_nudo):
    _s, _p, remedios = caso_nudo
    r = _remedio(remedios, "viga_b_mm")
    assert r.valor_actual == 300.0 and r.valor_sugerido == 350.0       # ¾·450 = 337,5 → 350
    u = di.nudos_des(_viga(350.0), 450.0, MAT, 3.0, 3)
    assert f"{u:.2f}" in r.mensaje


def test_un_remedio_por_causa_con_los_demas_pisos_nombrados(caso_nudo):
    _s, _p, remedios = caso_nudo
    claves = [(r.causa, r.parametro) for r in remedios]
    assert len(claves) == len(set(claves))
    assert "Aplica también a los pisos" in _remedio(remedios, "fc_mpa").mensaje


def test_remedio_verificado_cumple_al_reevaluar(caso_nudo):
    s, p, remedios = caso_nudo
    r = _remedio(remedios, "seccion_uniforme")
    assert r.verificado is True and r.seccion_mm is not None
    cap, ctx, mat = rem._contexto(p)
    c, b, h = r.seccion_mm
    ev = pp.evaluar_asignacion(p, (pp.Seccion(c, b, h),) * 3, cap, ctx, mat)
    assert ev.factible and f"{ev.costo:,.0f}" in r.mensaje


def test_deriva_estimada_por_rigidez_c4():
    """Columna de 450 en Cali con 3 pisos: deriva > 1 %; la estimación es ⌈450·(Δ/0,01)^¼ / 50⌉·50."""
    s, p = _proyecto()
    cap, ctx, mat = rem._contexto(p)
    ev = pp.evaluar_asignacion(p, (pp.Seccion(450.0, 300.0, 600.0),) * 3, cap, ctx, mat)
    d = max(x.deriva for x in ev.pisos)
    assert d > 0.01
    r = _remedio(rem.remediar_diseno(p, s.columnas_mm, s.bases_mm, s.alturas_viga_mm), "columna_mm", "deriva")
    assert r.valor_sugerido == math.ceil(450.0 * (d / 0.01) ** 0.25 / 50 - 1e-9) * 50


# ------------------------------------------------------------------ remedios de la cartilla
def test_traslapo_entre_diametros_distintos_c_12_15_3():
    """C.12.15.3: el mayor entre ℓd de la barra mayor y el traslapo de la menor; no 1,3·ℓd de la mayor."""
    ld7 = _fig.longitud_desarrollo_traccion_mm("7", 28.0, 420.0)
    lap6 = _fig.traslapo_traccion_mm("6", 28.0, 420.0, "B")
    assert cart._traslapo_mm(("6", "7"), 28.0, 420.0) == pytest.approx(max(ld7, lap6))
    assert cart._traslapo_mm(("6", "7"), 28.0, 420.0) < _fig.traslapo_traccion_mm("7", 28.0, 420.0, "B")
    assert cart._traslapo_mm(("7", "7"), 28.0, 420.0) == pytest.approx(1.3 * ld7)


def test_traslapo_que_no_cabe_sugiere_empalme_mecanico_y_barra_menor():
    s, p = _proyecto()
    dc = type("dc", (), {"n_barras": 8, "dia": "8"})
    pisos = [type("rp", (), {"columna": dc})]
    e = cart.TraslapoNoCabe(1, ("8",), _fig.traslapo_traccion_mm("8", 28.0, 420.0, "B"), 2400.0)
    rs = rem.remediar_cartilla(e, p, pisos, 28.0)
    assert rs[0].parametro == "empalme" and rs[0].numeral == "C.21.1.6"
    barra = rs[1]
    d = str(int(barra.valor_sugerido))
    assert _fig.traslapo_traccion_mm(d, 28.0, 420.0, "B") <= 1200.0                 # cabe en hp/2
    assert all(_fig.traslapo_traccion_mm(str(x), 28.0, 420.0, "B") > 1200.0 for x in range(int(d) + 1, 8))   # la mayor que cabe
    n = math.ceil(8 * _V.AREA_MM2["8"] / _V.AREA_MM2[d])
    assert f"{n} barras #{d}" in barra.mensaje
    assert "#8" in str(e) and cart.TraslapoNoCabe(2, ("6", "7"), 2000.0, 3000.0).dia == "7"


def test_arranque_que_no_cabe_sugiere_la_altura_minima():
    s, p = _proyecto()
    e = cart.ArranqueNoCabe("6", 400.0, 512.3, 330.0, 360.0)
    (r,) = rem.remediar_cartilla(e, p, [], 28.0)
    assert r.parametro == "altura_cimentacion_mm" and r.valor_sugerido == 550.0 and r.verificado


def test_las_abstenciones_de_la_cartilla_siguen_siendo_valueerror():
    assert issubclass(cart.TraslapoNoCabe, ValueError) and issubclass(cart.ArranqueNoCabe, ValueError)


# ------------------------------------------------------------------ despiece por etapas
def test_grupos_se_parten_en_el_tope_por_grupo():
    renglones = [cart.Renglon("C1-E", "columna", 1, "estribo", "3", "estribo", 2500, 1.6, "C.7.10")]
    gs = p2p._grupos(renglones)
    assert [g.cantidad for g in gs] == [1000, 1000, 500] and all(g.largo_m == 1.6 for g in gs)


def test_despiece_por_piso_cuando_no_cabe_en_uno(monkeypatch):
    base = dict(luces_m=[5.0], alturas_piso_m=[3.0, 3.0], carga_muerta_kn_m=20.0, carga_viva_kn_m=8.0,
                calidad_concreto="4000", perfil_suelo="D", municipio="Barranquilla", departamento="Atlántico",
                columnas_mm=[350.0, 450.0], bases_mm=[300.0], alturas_viga_mm=[400.0, 500.0])
    monkeypatch.setattr(p2p, "_cabe_en_un_despiece", lambda renglones: False)      # como si pasara los topes
    v = p2p.punta_a_punta_contrato(p2p.SolicitudPuntaAPunta(**base)).valor
    assert v.completo and v.despiece is None and [d.piso for d in v.despiece_por_piso] == [1, 2]
    assert v.kg_comprados == pytest.approx(sum(d.despiece.kg_comprados_ilp for d in v.despiece_por_piso))
    for d in v.despiece_por_piso:              # cada etapa corta las piezas de su piso (más traslapos de las que no caben)
        util = sum(x.longitud_util_m for x in d.despiece.por_diametro)
        piezas = [r for r in v.cartilla if r.piso == d.piso]
        tol = 5e-4 * sum(r.cantidad for r in piezas)            # el despiece agrupa las longitudes al milímetro
        assert util >= sum(r.cantidad * r.longitud_corte_m for r in piezas) - tol


def test_punta_a_punta_que_se_abstiene_trae_remedios():
    base = dict(luces_m=[6.0, 6.0], alturas_piso_m=[3.0, 3.0, 3.0], carga_muerta_kn_m=45.0, carga_viva_kn_m=10.0,
                calidad_concreto="4000", perfil_suelo="D", municipio="Cali", departamento="Valle del Cauca",
                columnas_mm=[450.0], bases_mm=[300.0], alturas_viga_mm=[600.0])
    v = p2p.punta_a_punta_contrato(p2p.SolicitudPuntaAPunta(**base)).valor
    assert v.fase_detenida == "diseno_por_pisos" and v.cartilla == []
    assert any(r.verificado and r.seccion_mm for r in v.remedios)
    assert {r.parametro for r in v.remedios} >= {"columna_mm", "fc_mpa", "viga_b_mm", "seccion_uniforme"}
    assert p2p.punta_a_punta_contrato(p2p.SolicitudPuntaAPunta(**base, remediar=False)).valor.remedios == []


# ------------------------------------------------------------------ C.21.6.3.2 dentro del diseño de la columna
_COL8 = type("c", (), {"dia": "8", "estribo": "3", "n_cara": 4})
_COL7 = type("c", (), {"dia": "7", "estribo": "3", "n_cara": 4})


def test_traslapo_columna_cabe_a_mano():
    """#8 en columna de 500 con 4 por cara: buenas condiciones (libre 74,4 ≥ 2db) → traslapo 1,3·420/(1,7·√28)·25,4 =
    1541,7 mm. No cabe en un piso de 3,0 m (hp/2 = 1500) y sí en uno de 3,2 m (1600). En DMO no aplica."""
    lap = 1.3 * 420 / (1.7 * math.sqrt(28.0)) * 25.4
    assert lap == pytest.approx(1541.7, abs=0.05)
    kw = dict(c=500.0, c_arriba=500.0, hp_mm=3000.0, primer_piso=False, recubrimiento_mm=40.0, fc=28.0, fy=420.0)
    assert not pp.traslapo_columna_cabe("DES", _COL8, arriba=_COL8, hp_arriba_mm=3000.0, **kw)
    assert pp.traslapo_columna_cabe("DES", _COL8, arriba=_COL8, hp_arriba_mm=3200.0, **kw)
    assert pp.traslapo_columna_cabe("DMO", _COL8, arriba=_COL8, hp_arriba_mm=3000.0, **kw)
    # #7 con #8 arriba: C.12.15.3 → max(ℓd #8 = 1186, traslapo #7 = 1,3·ℓd #7 = 1350) = 1350 ≤ 1500
    assert pp.traslapo_columna_cabe("DES", _COL7, arriba=_COL8, hp_arriba_mm=3000.0, **kw)


def test_traslapo_del_arranque_en_el_primer_piso():
    kw = dict(c=500.0, arriba=None, c_arriba=None, hp_arriba_mm=None, recubrimiento_mm=40.0, fc=28.0, fy=420.0)
    assert not pp.traslapo_columna_cabe("DES", _COL8, hp_mm=3000.0, primer_piso=True, **kw)
    assert pp.traslapo_columna_cabe("DES", _COL8, hp_mm=3400.0, primer_piso=True, **kw)
    assert pp.traslapo_columna_cabe("DES", _COL8, hp_mm=3000.0, primer_piso=False, **kw)


@pytest.fixture(scope="module")
def ocho_pisos():
    base = dict(luces_m=[6.0, 6.0], alturas_piso_m=[3.4] + [3.0] * 7, carga_muerta_kn_m=24.0, carga_viva_kn_m=9.0,
                calidad_concreto="4000", perfil_suelo="D", municipio="Pereira", departamento="Risaralda",
                columnas_mm=[500.0, 650.0, 800.0, 950.0], bases_mm=[300.0, 400.0, 500.0],
                alturas_viga_mm=[500.0, 650.0, 800.0, 950.0])
    d = p2p.SolicitudPuntaAPunta(**{**base, "alturas_piso_m": [3.4, 3.0]}).model_dump()
    d.update(base)                                   # 8 pisos: por encima del tope de la API (MAX_PISOS)
    return p2p.punta_a_punta_contrato(p2p.SolicitudPuntaAPunta.model_construct(**d)).valor


def test_ocho_pisos_des_completo_con_traslapos_en_la_mitad_central(ocho_pisos):
    """Cada traslapo de la cartilla, despejado de la longitud de corte (hp − hp/4 + hp_arriba/4 + traslapo), cabe en la
    mitad central del piso de arriba, y es el de C.12.15.3 con la fila de C.12.2.2 que demuestra la geometría."""
    v = ocho_pisos
    assert v.completo and v.fase_detenida is None
    hp = [3400.0] + [3000.0] * 7
    cols = {c.piso: c for c in v.refuerzo_columnas}
    for k in range(1, 8):
        r = next(x for x in v.cartilla if x.marca == f"C{k}-L")
        lap = r.longitud_corte_m * 1000 - (hp[k - 1] - hp[k - 1] / 4 + hp[k] / 4)
        assert lap <= hp[k] / 2 + 1e-6
        abajo, arriba = cols[k], cols[k + 1]
        ca = type("c", (), {"dia": abajo.barra, "estribo": abajo.estribo, "n_cara": (abajo.n_barras + 4) // 4})
        cb = type("c", (), {"dia": arriba.barra, "estribo": arriba.estribo, "n_cara": (arriba.n_barras + 4) // 4})
        cond = cart.condiciones_ld_columna((ca, cb), (abajo.lado_mm, arriba.lado_mm), 40.0)
        assert lap == pytest.approx(cart._traslapo_mm((abajo.barra, arriba.barra), 28.0, 420.0, cond.buenas), abs=1e-3)


# ------------------------------------------------------------------ empalmes mecánicos tipo 2 (C.21.1.6) y tope de 10 pisos
def _proy(**kw):
    base = dict(luces_m=(6.0,), alturas_piso_m=(3.0, 3.0), carga_muerta_kn_m=24.0, carga_viva_kn_m=9.0,
                calidad_concreto="4000", capacidad="DES")
    base.update(kw)
    return _dp.ProyectoPortico(**base)


def test_empalme_a_mano():
    """#8 en 500 mm, 4 por cara (buenas condiciones): traslapo 1541,7 mm > hp/2 = 1500. Sin empalmes mecánicos se abstiene;
    con ellos es tipo 2 en las 2 líneas × 12 barras = 24, y el piso con el que cabría es 2·1541,7 = 3083 mm."""
    a = [_COL8, _COL8]
    a[0] = type("c", (), {"dia": "8", "estribo": "3", "n_cara": 4, "n_barras": 12})
    with pytest.raises(cart.TraslapoNoCabe):
        cart.empalme(_proy(), "DES", 3000.0, (a[0], _COL8), (500.0, 500.0), 28.0, 2, 2)
    e = cart.empalme(_proy(empalme_mecanico_columnas=True), "DES", 3000.0, (a[0], _COL8), (500.0, 500.0), 28.0, 2, 2)
    assert e.tipo == "mecanico_tipo_2" and e.n_mecanicos == 24
    assert e.traslapo_mm == pytest.approx(1541.7, abs=0.05) and e.hp_minima_traslapo_mm == pytest.approx(3083.4, abs=0.1)
    assert cart.empalme(_proy(), "DES", 3200.0, (a[0], _COL8), (500.0, 500.0), 28.0, 2, 2).tipo == "traslapo"
    assert cart.empalme(_proy(), "DMO", 3000.0, (a[0], _COL8), (500.0, 500.0), 28.0, 2, 2).tipo == "traslapo"
    info = cart.empalme(_proy(), "DES", 3000.0, (a[0], _COL8), (500.0, 500.0), 28.0, 2, 2, abstenerse=False)
    assert info.tipo == "no_cabe" and info.n_mecanicos == 0


def test_api_acepta_10_pisos_y_no_11():
    base = dict(luces_m=[6.0], carga_muerta_kn_m=24.0, carga_viva_kn_m=9.0, calidad_concreto="4000", capacidad="DES",
                perfil_suelo="D", municipio="Pereira", departamento="Risaralda",
                columnas_mm=[500.0], bases_mm=[300.0], alturas_viga_mm=[500.0])
    assert len(p2p.SolicitudPuntaAPunta(alturas_piso_m=[3.0] * 10, **base).alturas_piso_m) == 10
    with pytest.raises(ValueError, match="at most 10"):
        p2p.SolicitudPuntaAPunta(alturas_piso_m=[3.0] * 11, **base)


@pytest.fixture(scope="module")
def doce_pisos_mecanicos():
    base = dict(luces_m=[6.0, 6.0], alturas_piso_m=[3.4] + [3.0] * 11, carga_muerta_kn_m=24.0, carga_viva_kn_m=9.0,
                calidad_concreto="4000", perfil_suelo="D", municipio="Pereira", departamento="Risaralda",
                columnas_mm=[500.0, 650.0, 800.0, 950.0], bases_mm=[300.0, 400.0, 500.0],
                alturas_viga_mm=[500.0, 650.0, 800.0, 950.0])
    d = p2p.SolicitudPuntaAPunta(**{**base, "alturas_piso_m": [3.4, 3.0]}).model_dump()
    d.update(base, empalmes_mecanicos=True)          # 12 pisos: por encima del tope de la API
    return p2p.punta_a_punta_contrato(p2p.SolicitudPuntaAPunta.model_construct(**d)), d


def test_doce_pisos_con_empalmes_mecanicos_solo_donde_el_traslapo_no_cabe(doce_pisos_mecanicos):
    """El empalme mecánico aparece solo donde ningún traslapo cabe: cada piso con mecánico tiene traslapo > hp/2 del de
    arriba y hp mínima = 2·traslapo; los demás traslapan dentro de hp/2. El conteo = líneas × barras."""
    res, d = doce_pisos_mecanicos
    v = res.valor
    assert v.completo
    hp = [h * 1000 for h in d["alturas_piso_m"]]
    mec = 0
    for c in v.refuerzo_columnas[:-1]:
        arriba = hp[c.piso]
        assert c.hp_minima_traslapo_mm == pytest.approx(2 * c.traslapo_mm)
        if c.empalme == "mecanico_tipo_2":
            assert c.traslapo_mm > arriba / 2 and c.empalmes_mecanicos == 3 * c.n_barras
            mec += 1
        else:
            assert c.empalme == "traslapo" and c.traslapo_mm <= arriba / 2 + 1e-6
    assert mec >= 1 and v.refuerzo_columnas[-1].empalme == "ninguno"
    assert any("empalmes mecánicos tipo 2" in a for a in res.advertencias)


def test_doce_pisos_sin_empalmes_mecanicos_se_abstiene_y_lo_propone():
    base = dict(luces_m=[6.0, 6.0], alturas_piso_m=[3.4] + [3.0] * 11, carga_muerta_kn_m=24.0, carga_viva_kn_m=9.0,
                calidad_concreto="4000", perfil_suelo="D", municipio="Pereira", departamento="Risaralda",
                columnas_mm=[500.0, 650.0, 800.0, 950.0], bases_mm=[300.0, 400.0, 500.0],
                alturas_viga_mm=[500.0, 650.0, 800.0, 950.0])
    d = p2p.SolicitudPuntaAPunta(**{**base, "alturas_piso_m": [3.4, 3.0]}).model_dump()
    d.update(base)
    v = p2p.punta_a_punta_contrato(p2p.SolicitudPuntaAPunta.model_construct(**d)).valor
    assert not v.completo and v.fase_detenida == "diseno_por_pisos"
    assert any(r.parametro == "empalme" and "empalmes_mecanicos = true" in r.mensaje for r in v.remedios)
