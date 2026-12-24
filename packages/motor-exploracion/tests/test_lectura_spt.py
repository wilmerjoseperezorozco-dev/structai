"""Validación sin archivos reales (#1517): se inventa un sondeo conocido, se daña de una forma conocida y se exige que el lector
recupere el valor exacto o lo señale. Lo prohibido es un valor equivocado sin aviso."""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.lectura_spt import leer_spt

CASOS = 100


def sondeos(r):
    """Verdad: [(sondeo, profundidad en m, g1, g2, g3)]."""
    return [(f"S-{s}", round(1.5 * k + r.choice((0, 0.05, 0.1)), 2), r.randint(1, 20), r.randint(1, 30), r.randint(1, 30))
            for s in range(1, r.randint(2, 4)) for k in range(1, r.randint(4, 14))]


def tabla(v, prof="Profundidad (m)", f=lambda p: p, n="N"):
    return [["Sondeo", prof, "0-15 cm", "15-30 cm", "30-45 cm", n]] + [[s, f(p), a, b, c, b + c] for s, p, a, b, c in v]


def revisar(t, v, exige_exacto=True):
    """Cero errores en silencio; si `exige_exacto`, además no puede faltar nada."""
    L = leer_spt(t)
    senaladas = {(p.fila, p.campo) for p in L.problemas}
    leidos = {(e.sondeo, i): e for i, e in enumerate(L.ensayos)}
    if exige_exacto:
        assert L.legible and len(L.ensayos) == len(v), L.problemas
        for (s, p, a, b, c), e in zip(v, leidos.values()):
            assert (e.sondeo, e.golpes, e.n_campo) == (s, (a, b, c), b + c)
            assert e.profundidad_m == pytest.approx(p, abs=0.002)
    return L, senaladas


def test_ida_y_vuelta_exacta():
    for k in range(CASOS):
        v = sondeos(random.Random(k))
        L, _ = revisar(tabla(v), v)
        assert not L.problemas and all(e.comprobable for e in L.ensayos)


def _columnas(t, r, v):
    o = r.sample(range(6), 6)
    return [[f[j] for j in o] for f in t]


def _titulos_encima(t, r, v):
    return [["ESTUDIO DE SUELOS"], [], ["Proyecto", "X", None, "Hoja 1"]] + t


def _comas(t, r, v):
    return [t[0]] + [[str(x).replace(".", ",") if j == 1 else x for j, x in enumerate(f)] for f in t[1:]]


def _combinadas(t, r, v):
    return [t[0]] + [[None if i and f[0] == t[i][0] else f[0], *f[1:]] for i, f in enumerate(t[1:])]


def _blancos(t, r, v):
    out = []
    for f in t:
        out += [f] + ([[None] * 6] if r.random() < 0.3 else [])
    return out


def _textos(t, r, v):
    return [t[0]] + [[f" {x} " for x in f] for f in t[1:]]


def _otros_titulos(t, r, v):
    return [["PERFORACIÓN", "Prof. [mts]", "N1", "N2", "N3", "N campo (golpes/pie)"]] + t[1:]


def _sin_n(t, r, v):
    return [f[:5] for f in t]


def _en_cm(t, r, v):
    return tabla(v, "Profundidad (cm)", lambda p: round(p * 100, 3))


def _en_pies(t, r, v):
    return tabla(v, "Depth (ft)", lambda p: round(p / 0.3048, 3))


@pytest.mark.parametrize("cambio", [_columnas, _titulos_encima, _comas, _combinadas, _blancos, _textos, _otros_titulos, _sin_n, _en_cm, _en_pies])
def test_un_cambio_de_forma_no_cambia_el_resultado(cambio):
    for k in range(CASOS):
        r = random.Random(1000 + k)
        v = sondeos(r)
        revisar(cambio(tabla(v), r, v), v)


def test_un_digito_mal_copiado_se_senala_y_no_entrega_n():
    for k in range(CASOS):
        r = random.Random(2000 + k)
        v = sondeos(r)
        t, i, j = tabla(v), r.randrange(1, len(v) + 1), r.choice((3, 4, 5))
        t[i][j] += r.choice((-1, 1, 10))
        L, mal = revisar(t, v, exige_exacto=False)
        assert L.ensayos[i - 1].n_campo is None and mal and {f for f, _ in mal} == {i + 1}


@pytest.mark.parametrize("escrito", ["R", "Rechazo", "50/10", ">50", "50+", "REFUSAL"])
@pytest.mark.parametrize("col", [3, 4, 5])
def test_un_rechazo_nunca_se_vuelve_n(escrito, col):
    v = sondeos(random.Random(7))
    t = tabla(v)
    t[2][col] = escrito
    e = leer_spt(t).ensayos[1]
    assert e.rechazo and e.n_campo is None


@pytest.mark.parametrize("malo", ["=B2+1", "12?", "doce", "1.5.0", -3, 4.5, float("nan"), True])
def test_una_celda_dudosa_no_se_adivina(malo):
    v = sondeos(random.Random(8))
    t = tabla(v)
    t[2][5] = malo
    L = leer_spt(t)
    assert L.ensayos[1].n_campo is None and any(p.fila == 3 for p in L.problemas)


def test_sin_unidad_no_hay_profundidad():
    L = leer_spt(tabla(sondeos(random.Random(9)), "Profundidad"))
    assert L.unidad_profundidad is None and all(e.profundidad_m is None for e in L.ensayos) and L.problemas


def test_columna_en_cm_con_titulo_en_metros_se_senala():
    for k in range(CASOS):
        v = sondeos(random.Random(3000 + k))
        L = leer_spt(tabla(v, f=lambda p: p * 100))
        assert all(e.profundidad_m is None for e in L.ensayos) and len(L.problemas) >= len(v)


def test_profundidad_que_retrocede_se_senala():
    v = sondeos(random.Random(10))
    t = tabla(v)
    t[2][1], t[3][1] = t[3][1], t[2][1]
    assert any(p.campo == "profundidad" and p.fila == 4 for p in leer_spt(t).problemas)


def test_un_ensayo_con_cono_se_senala_y_lo_ignorado_se_declara():
    v = sondeos(random.Random(12))
    t = [f + (["Tipo (C=cono, S=cuchara)", "Humedad (%)"] if i == 0 else ["C" if i == 2 else "S", 12]) for i, f in enumerate(tabla(v))]
    L = leer_spt(t)
    assert [p.fila for p in L.problemas if p.campo == "tipo"] == [3] and L.ignoradas == ["Humedad (%)"]


def test_n60_no_se_confunde_con_n_de_campo():
    v = sondeos(random.Random(11))
    t = [[f[0], f[1], f[5]] for f in tabla(v, n="N60")]
    L = leer_spt(t)
    assert all(e.n_campo is None and e.n60 == b + c for e, (_, _, _, b, c) in zip(L.ensayos, v))


@pytest.mark.parametrize("t", [[], [["a", "b"], [1, 2]], [["Profundidad (m)", "N", "N"], [1.5, 3, 4]], [["Profundidad (m)", "N"]]])
def test_lo_que_no_es_una_tabla_se_rechaza(t):
    L = leer_spt(t)
    assert not L.legible and L.problemas


def test_limite_declarado_sin_golpes_por_tramo_un_error_no_se_ve():
    """No es un logro: deja escrito que sin la suma no hay cómo atrapar un N mal copiado."""
    t = [["Sondeo", "Profundidad (m)", "N"], ["S-1", 1.5, 21]]      # el informe decía 12
    L = leer_spt(t)
    assert L.ensayos[0].n_campo == 21 and not L.ensayos[0].comprobable and not L.problemas
