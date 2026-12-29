"""Cada familia contra una solución que no usa ese método (R21), en todo su dominio de entrada."""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest
from pydantic import ValidationError

from src import CATALOGO, SolicitudModeloNumerico, modelo_numerico
from src import aguas_someras as ag
from src import boltzmann, contorno, diferencias, discretos, mef

BASE = {
    "elementos_finitos": dict(luz_x_m=5, luz_y_m=6, espesor_mm=150, modulo_elasticidad_mpa=21500, poisson=0.2, carga_kn_m2=8, balasto_kn_m3=0),
    "volumenes_finitos": dict(nivel_aguas_arriba_m=4, nivel_aguas_abajo_m=1, longitud_canal_m=400, tiempo_s=10),
    "sin_malla": dict(nivel_aguas_arriba_m=4, nivel_aguas_abajo_m=1, longitud_canal_m=400, tiempo_s=10),
    "diferencias_finitas": dict(espesor_m=6, cv_m2_ano=2, drenaje="dos_caras", tiempo_anos=1, exceso_inicial_kpa=50, numero_difusion=0.25),
    "elementos_discretos": dict(pendiente_grados=35, friccion=0.5, radio_m=0.4, recorrido_m=30),
    "elementos_contorno": dict(largo_paralelo_al_flujo_m=4, ancho_transversal_m=1.5, velocidad_m_s=2),
    "lattice_boltzmann": dict(fraccion_solida=0.1, diametro_m=0.001)}


def _r(fam, **c):
    return modelo_numerico(SolicitudModeloNumerico(problema={"familia": fam, **BASE[fam], **c}))


@pytest.mark.parametrize("fam", list(BASE))
def test_caso_base_fiable(fam):
    r = _r(fam)
    v = r.valor
    assert v.fiable, (v.convergencia, r.advertencias)
    assert v.familia == fam and len(v.convergencia) == 3 and len(v.perfil.puntos) >= 4
    if fam != "lattice_boltzmann":                       # allí el borde en escalones rompe la monotonía
        e = [n.error_porcentaje for n in v.convergencia]
        assert e[0] > e[1] > e[2]


def _al_azar(rnd, fam):
    if fam == "elementos_finitos":
        a = rnd.uniform(2, 10)
        return dict(luz_x_m=a, luz_y_m=min(20, a * rnd.uniform(1, 4)), espesor_mm=rnd.uniform(100, 200), balasto_kn_m3=rnd.choice([0, 1000, 20000]),
                    poisson=rnd.uniform(0, 0.4))
    if fam in ("volumenes_finitos", "sin_malla"):
        h, t = rnd.uniform(0.5, 20), rnd.uniform(1, 60)
        return dict(nivel_aguas_arriba_m=h, nivel_aguas_abajo_m=rnd.choice([0, h * rnd.uniform(0.2, 0.9)]), tiempo_s=t,
                    longitud_canal_m=2 * math.sqrt(9.80665 * h) * t / rnd.uniform(0.2, 0.349))
    if fam == "diferencias_finitas":
        return dict(tiempo_anos=rnd.uniform(0.1, 8), numero_difusion=rnd.uniform(0.1, 0.5))
    if fam == "elementos_discretos":
        return dict(pendiente_grados=rnd.uniform(10, 75), friccion=rnd.uniform(0.05, 1.2), radio_m=rnd.uniform(0.1, 3), recorrido_m=rnd.uniform(2, 60))
    a = rnd.uniform(0.5, 10)
    return dict(largo_paralelo_al_flujo_m=a, ancho_transversal_m=a * rnd.uniform(0.21, 4.9), velocidad_m_s=rnd.uniform(0.2, 6))


@pytest.mark.parametrize("fam,n", [("elementos_finitos", 40), ("volumenes_finitos", 30), ("sin_malla", 6), ("diferencias_finitas", 60),
                                   ("elementos_discretos", 25), ("elementos_contorno", 40)])
def test_todo_el_dominio_dentro_de_la_tolerancia(fam, n):
    rnd = random.Random(11)
    for _ in range(n):
        c = _al_azar(rnd, fam)
        r = _r(fam, **c)
        v = r.valor
        assert v.convergencia[-1].error_porcentaje <= v.tolerancia_porcentaje, (c, v.convergencia)
        assert [m.fiable for m in v.resultados] == [abs(m.error_porcentaje) <= v.tolerancia_porcentaje for m in v.resultados]
        assert v.fiable == all(m.fiable for m in v.resultados), c
        assert v.fiable or all(m.nombre in " ".join(r.advertencias) for m in v.resultados if not m.fiable)
        if fam in ("diferencias_finitas", "elementos_discretos", "elementos_contorno"):
            assert v.fiable, c


@pytest.mark.parametrize("fam,datos", [
    ("elementos_finitos", dict(luz_x_m=4, luz_y_m=4, espesor_mm=100, modulo_elasticidad_mpa=5000, poisson=0.3, carga_kn_m2=10, balasto_kn_m3=200000)),
    ("volumenes_finitos", dict(nivel_aguas_arriba_m=10, nivel_aguas_abajo_m=0, longitud_canal_m=1000, tiempo_s=1)),
    ("volumenes_finitos", dict(nivel_aguas_arriba_m=10, nivel_aguas_abajo_m=0, longitud_canal_m=1000, tiempo_s=0.01))])
def test_no_es_fiable_si_un_resultado_se_aparta_1632_1633(fam, datos):
    """La malla converge en la flecha o en el volumen, pero los momentos, la lámina o el frente quedan lejos."""
    r = _r(fam, **datos)
    malos = [m for m in r.valor.resultados if abs(m.error_porcentaje) > r.valor.tolerancia_porcentaje]
    assert malos and not r.valor.fiable and r.en_borde_dominio and not any(m.fiable for m in malos)
    assert any(malos[0].nombre in a for a in r.advertencias)


@pytest.mark.parametrize("dif", [1e-15, 1e-12, 1e-6, 1e-2])
def test_presa_casi_uniforme_1631(dif):
    """Con láminas casi iguales el frente viaja a √(g·h) y nada divide por cero."""
    hl, hr = 4.0, 4.0 - dif
    assert ag.velocidad_frente(hl, hr) == pytest.approx(math.sqrt(ag.G * 4), rel=1e-2 if dif == 1e-2 else 1e-5)
    h, u = ag.exacta(np.linspace(-50, 50, 21), 2.0, hl, hr)
    assert np.isfinite(h).all() and np.isfinite(u).all() and h.min() >= hr - 1e-12 and h.max() <= hl + 1e-12


def test_navier_contra_valores_de_timoshenko():
    """Placa cuadrada, ν = 0,3: w = 0,00406 qa⁴/D y M = 0,0479 qa²."""
    w, mx, my = mef.navier(1, 1, 1, 0.3, 1, 0)
    assert (w, mx, my) == pytest.approx((0.00406, 0.0479, 0.0479), abs=6e-5)


def test_mef_orden_dos():
    w = mef.navier(5, 8, 5000, 0.2, 10, 0)[0]
    e = [mef.placa(5, 8, 5000, 0.2, 10, 0, n)[0] / w - 1 for n in (8, 16)]
    assert e[0] / e[1] == pytest.approx(4, abs=0.2)


def test_presa_exacta_cumple_sus_ecuaciones():
    """Ritter: 4/9 de lámina en la presa. Stoker: el salto cumple masa y momentum (Rankine–Hugoniot)."""
    assert float(ag.exacta(0.0, 3.0, 9.0, 0)[0]) == pytest.approx(4.0)
    hl, hr = 5.0, 1.5
    s = ag.velocidad_frente(hl, hr)
    h, u = (float(z) for z in ag.exacta(0.999 * s * 4, 4.0, hl, hr))
    assert s * (h - hr) == pytest.approx(h * u)
    assert s * h * u == pytest.approx(h * u * u + ag.G / 2 * (h * h - hr * hr))


def test_volumenes_conservan_la_masa():
    for hr in (0, 2):
        assert ag.volumenes(5, hr, 500, 15, 200)[2] < 1e-9


def test_sph_y_volumenes_dan_lo_mismo_sin_verse():
    a, b = (_r(f).valor.resultados for f in ("volumenes_finitos", "sin_malla"))
    assert a[0].calculado == pytest.approx(b[0].calculado, rel=0.03) and a[1].calculado == pytest.approx(b[1].calculado, rel=0.05)


def test_frente_seco_corto_se_advierte():
    r = _r("sin_malla", nivel_aguas_abajo_m=0)
    assert r.valor.resultados[1].error_porcentaje < -5 and any("evacuación" in a for a in r.advertencias)


def test_diferencias_explota_por_encima_de_medio():
    assert diferencias.explicito(0.3, 0.5, 40)[3] and not diferencias.explicito(0.3, 0.55, 40)[3]
    r = _r("diferencias_finitas", numero_difusion=0.8)
    assert not r.valor.fiable and "INESTABLE" in r.valor.lectura
    assert abs(r.valor.resultados[0].error_porcentaje) < 1          # lo que se muestra viene de la corrida estable


def test_terzaghi_valores_conocidos():
    assert diferencias.grado_exacto(0.197) == pytest.approx(0.50, abs=0.002)
    assert diferencias.grado_exacto(0.848) == pytest.approx(0.90, abs=0.001)


def test_roca_cambia_de_rodar_a_resbalar_donde_dice_la_teoria():
    mu = 0.2
    lim = math.atan(3.5 * mu)
    assert discretos.simular(lim - 0.02, mu, 0.5, 10, 40)[3] < 0.05
    assert discretos.simular(lim + 0.02, mu, 0.5, 10, 40)[3] > 0.95


def test_pila_circular_duplica_la_velocidad():
    th, v = contorno.pila(1, 1, 1, 128)
    assert abs(v).max() == pytest.approx(2, rel=2e-3) and np.abs(v - contorno.exacta(1, 1, 1, th)).max() < 0.01


def test_boltzmann_contra_drummond_y_tahir():
    """También contra Sangani y Acrivos (1982), arrastre 24,83 y 51,53 para c = 0,1 y 0,2."""
    assert 1 / boltzmann.permeabilidad_exacta(0.1) == pytest.approx(24.83, rel=0.005)
    assert 1 / boltzmann.permeabilidad_exacta(0.2) == pytest.approx(51.53, rel=0.02)
    for c in (0.05, 0.15, 0.2):
        assert _r("lattice_boltzmann", fraccion_solida=c).valor.fiable


@pytest.mark.parametrize("fam,c", [
    ("elementos_finitos", dict(espesor_mm=800)), ("elementos_finitos", dict(luz_y_m=20, luz_x_m=2)), ("volumenes_finitos", dict(nivel_aguas_abajo_m=5)),
    ("volumenes_finitos", dict(tiempo_s=60)), ("sin_malla", dict(nivel_aguas_abajo_m=0.1)), ("elementos_contorno", dict(ancho_transversal_m=30)),
    ("lattice_boltzmann", dict(fraccion_solida=0.5)), ("elementos_discretos", dict(inventado=1))])
def test_fuera_de_dominio(fam, c):
    with pytest.raises(ValidationError):
        _r(fam, **c)


def test_consolidacion_terminada_o_recien_empezada():
    for t in (0.01, 400):
        with pytest.raises(ValueError):
            _r("diferencias_finitas", tiempo_anos=t)


def test_catalogo_completo():
    fams = [f.familia for f in CATALOGO.familias]
    assert sorted(fams) == sorted(BASE) and {d.primera_opcion for d in CATALOGO.decisiones} == set(BASE)
