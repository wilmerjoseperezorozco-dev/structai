"""Lote 14 de la auditoría (#336): entradas y salidas no finitas, giros que no son de 90°, cumbres y presupuesto."""
import math
import os
import sys
from dataclasses import replace

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import bombas as bo  # noqa: E402
from src import hidraulica as h  # noqa: E402
from src import presupuesto as pr  # noqa: E402
from src import rociadores as ro  # noqa: E402
from src import soportes as so  # noqa: E402
from src.contrato_api import SolicitudHidraulicaApi, hidraulica_contrato  # noqa: E402
from src.requisitos import Edificacion, sistemas_exigidos  # noqa: E402

TUB = h.Tuberia("4in", 0.1, 120)
DEM = h.Demanda(80, 50, 0, 0, "prueba")
LE = {("codo90", "4in"): 5.0, ("te_lateral", "4in"): 6.0}


def _red(*puntos, **kw):
    t = list(zip(puntos, puntos[1:]))
    return h.calcular(t, puntos[0], [puntos[-1]], kw.pop("demanda", DEM), kw.pop("tub", TUB), LE)


@pytest.mark.parametrize("fin", [(20, 1, 0), (20, 10, 0), (5, 0, 0)])
def test_giro_que_no_es_de_90_se_rechaza(fin):
    with pytest.raises(ValueError, match="giros de 90"):
        _red((0, 0, 0), (10, 0, 0), fin)


def test_giro_recto_y_de_90_siguen_igual_en_cualquier_orientacion():
    assert _red((0, 0, 0), (10, 0, 0), (20, 0, 0)).tramos[1].accesorios == []
    assert _red((0, 0, 0), (10, 0, 0), (10, 10, 0)).tramos[1].accesorios == ["codo90"]
    assert _red((0, 0, 0), (10, 10, 0), (0, 20, 0)).tramos[1].accesorios == ["codo90"]      # red girada 45° en planta


def test_verificar_recalcula_la_velocidad_y_no_acepta_nan():
    dem = h.Demanda(80, 50, 0, 0, "prueba")
    r = _red((0, 0, 0), (10, 0, 0), demanda=dem, tub=h.Tuberia("1in", 0.0266, 120))
    assert h.verificar(r, dem) == [] and any("velocidad" in e for e in h.verificar(r, dem, 1.5))
    r.tramos[0].v_m_s = 0.0
    assert any("no es Q/A" in e for e in h.verificar(r, dem)) and any("velocidad" in e for e in h.verificar(r, dem, 1.5))
    for campo in ("p_alimentacion_kpa", "q_total_lpm", "q_rociadores_lpm"):
        assert h.verificar(replace(r, **{campo: math.nan}), dem) == ["la salida contiene valores no finitos: no se puede verificar"]


def _api(puntos, **kw):
    tub = dict(dn="4in", d_int_m=0.1, c_hw=120)
    base = dict(tramos=[dict(a=a, b=b, tuberia=tub) for a, b in zip(puntos, puntos[1:])], alimentacion=puntos[0], operan=[puntos[-1]],
                k_lpm_bar05=80, p_min_kpa=50, q_min_lpm=0, q_mangueras_lpm=0, fuente_demanda="prueba",
                longitudes_equivalentes=[dict(tipo="codo90", dn="4in", largo_m=5)])
    return SolicitudHidraulicaApi(**{**base, **kw})


def test_cumbre_bajo_la_atmosferica_se_dice():
    r = hidraulica_contrato(_api([(0, 0, 0), (0, 0, 30), (10, 0, 30), (10, 0, 0)]))
    assert r.valor.p_alimentacion_kpa > 0                       # los extremos se ven bien; la cumbre no
    assert r.en_borde_dominio and any("(10.0, 0.0, 30.0)" in a and "-24" in a for a in r.advertencias)
    plano = hidraulica_contrato(_api([(0, 0, 0), (10, 0, 0)]))
    assert not plano.en_borde_dominio and not any("atmosférica" in a for a in plano.advertencias)


@pytest.mark.parametrize("k", [1e-200, 1e-5])
def test_k_diminuto_es_error_de_dato_y_no_desborde(k):
    with pytest.raises(ValueError, match="revise K y q_min"):
        hidraulica_contrato(_api([(0, 0, 0), (10, 0, 0)], k_lpm_bar05=k, q_min_lpm=100))


@pytest.mark.parametrize("malo", [math.nan, math.inf])
def test_succion_y_criterio_de_curva_exigen_numeros(malo):
    base = dict(altitud_m=0, temperatura_c=20, z_agua_min_m=1, z_eje_bomba_m=0, tuberia=TUB, largo_m=5, admite_succion_negativa=False,
                fuente="prueba")
    bo.Succion(**base)
    for campo in ("altitud_m", "temperatura_c", "z_agua_min_m", "z_eje_bomba_m", "largo_m"):
        with pytest.raises(ValueError):
            bo.Succion(**{**base, campo: malo})
    for args in ((1.0, malo, None), (malo, 0.9, None), (1.0, None, None), (1.0, 1.2, 0.8)):
        with pytest.raises(ValueError):
            bo.CriterioCurva(*args)


def test_la_eficiencia_debe_cubrir_todo_lo_que_exigen_los_criterios():
    def bomba(q_ef):
        return bo.Bomba("B", 1000, 700, ((0, 900), (1500, 500)), ((0, 1), (1500, 3)), ((200, 0.6), (q_ef, 0.7)), 2, 1, 1)
    s = bo.Succion(0, 20, 2, 0, h.Tuberia("8in", 0.2, 120), 3, False, "prueba")
    c = bo.CriteriosBomba((bo.CriterioCurva(1.5, 0.65, None),), (0.5, 1.5), (1.0,), 0.5, (15, 30, 45), 1.0, 5, 50, "prueba")
    corta, completa = bo.verificar_bomba(bomba(1000), 1000, 400, s, c), bo.verificar_bomba(bomba(1500), 1000, 400, s, c)
    assert not corta.cumple and "eficiencia llega a 1000" in corta.motivos[0]
    assert completa.cumple, completa.motivos


def _sismo(**kw):
    return so.Sismo(**{**dict(aa=0.25, fa=1.15, i=1.0, sa=0.71875, hn_m=12, zona="alta", grupo_uso="II", capacidad="DES"), **kw})


@pytest.mark.parametrize("cambio", [dict(aa=-0.25), dict(sa=math.nan), dict(fa=0), dict(zona="baja"), dict(zona="intermedia"), dict(zona="media"),
                                    dict(grupo_uso="V"), dict(capacidad="X"), dict(heq_m=-1.0)])
def test_sismo_incoherente_se_rechaza(cambio):
    _sismo()
    with pytest.raises(ValueError):
        _sismo(**cambio)


def test_zona_segun_a_2_3_en_las_fronteras():
    assert so.exento(_sismo(aa=0.10, zona="baja")) and not so.exento(_sismo(aa=0.20, zona="intermedia"))
    _sismo(aa=0.05, zona="alta")                       # puede ser alta por Av: Aa sola no la contradice


C = ro.Criterios(4.6, 1.8, 2.3, 0.1, 12.0, 0.1, "prueba")


def test_dos_pisos_alineados_no_chocan_en_planta():
    p = [ro.Pano(0, 0, 3, 3, 2.8, "P0", 0.0), ro.Pano(0, 0, 3, 3, 5.8, "P1", 3.0)]
    assert ro.verificar(ro.distribuir(p, C), C) == []
    junto = [ro.Pano(0, 0, 1.5, 3, 2.8, "A", 0.0), ro.Pano(1.5, 0, 3, 3, 2.8, "B", 0.0)]       # mismo piso, a 1,5 m
    assert any("separación" in e for e in ro.verificar(ro.distribuir(junto, C), C))


def test_malla_con_un_hueco_no_pasa():
    d = ro.distribuir([ro.Pano(0, 0, 13, 9, 3, "P")], C)
    assert ro.verificar(d, C) == [] and d.mallas[0].nx >= 3
    m = d.mallas[0]
    del m.puntos[m.ny + 1]                              # uno interior
    assert any("no son la malla declarada" in e for e in ro.verificar(d, C))


def test_presupuesto_rechaza_cantidades_factores_y_precios_sin_sentido():
    precio = pr.PrecioItem("m", 100, 100, 100, "prueba")
    for q in (-10, math.nan, math.inf):
        with pytest.raises(ValueError):
            pr.Cantidad(("tubo", "2in"), "m", q, "x")
    with pytest.raises(ValueError):
        pr.PrecioItem("m", math.inf, math.inf, math.inf, "prueba")
    cant = [pr.Cantidad(("tubo", "2in"), "m", 10, "x")]
    for f in ((-1, -1, -1), (2, 1, 0), (1, 1, math.nan)):
        with pytest.raises(ValueError):
            pr.presupuestar(cant, {("tubo", "2in"): precio}, 100, {"tubo": f}, n=10)
    r = pr.presupuestar(cant, {("tubo", "2in"): precio}, 100, {"tubo": (1, 1, 1)}, n=10)
    assert r.total_moda == r.p50 == 1000


def test_partir_una_linea_recta_no_quita_acoples():
    def acoples(*xs):
        th = [h.TramoH((a, 0, 0), (b, 0, 0), TUB, b - a) for a, b in zip(xs, xs[1:])]
        q = {c.clave: c.cantidad for c in pr.accesorios_red(th, (0, 0, 0), [(xs[-1], 0, 0)], 6.0)}
        return q[("acople", "4in")], q[("torneado_extremo", "4in")]
    assert acoples(0, 12) == acoples(0, 6, 12) == (3, 4)


def _muestras(n=8):
    return [dict(costo=100.0 + 7 * i + (i % 3), area_m2=100 + 13 * i, pisos=1 + i % 4, gabinetes=1 + (i * i) % 5, q_lpm=500 + 37 * i * i, p_kpa=300 + 11 * i)
            for i in range(n)]


def test_modelo_de_costo_valida_costos_y_declara_el_pliegue_no_evaluable():
    m = _muestras()
    assert pr.ajustar_modelo(m).error_loo_rel is not None
    for malo in (0, math.nan, math.inf):
        with pytest.raises(ValueError):
            pr.ajustar_modelo([{**m[0], "costo": malo}, *m[1:]])
    with pytest.raises(ValueError, match="iguales"):
        pr.ajustar_modelo([{**d, "costo": 100.0} for d in m])
    unico = [{**d, "gabinetes": int(i == 0)} for i, d in enumerate(m)]
    assert pr.ajustar_modelo(unico).error_loo_rel is None


def test_grupo_mixto_sin_usos_queda_indeterminado():
    e = Edificacion(subgrupo="M", pisos=2, altura_m=6, area_total_m2=800)
    assert {x.estado for x in sistemas_exigidos(e)} == {"indeterminado"}
    assert all(x.pendientes for x in sistemas_exigidos(e))
