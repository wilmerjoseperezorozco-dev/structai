"""Preregistro de arcillas de Sudamérica: el programa se prueba con datos inventados, sin las bases reales."""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validacion"))
import arcillas_suramerica as a  # noqa: E402


def _fila(pais="Japan", lugar="Osaka", e0=1.2, cc=0.4, sitio=1, rem=None):
    return (sitio, pais, lugar, None, None, None, e0, cc, None, rem, 0, 0)


def _mundo(rng, n_zonas=60, pais=None, desfase=0.0):
    """Zonas con desfase propio (DE 0,3) y muestras con DE 0,2 alrededor de la fórmula."""
    f = []
    for z in range(n_zonas):
        dz = rng.normal(desfase, 0.3)
        for _ in range(6):
            e = float(rng.uniform(0.4, 3.5))
            f.append(_fila(pais or f"p{z % 12}", f"z{z}", e, a.cc_azzouz(e) * math.exp(dz + rng.normal(0, 0.2)), z))
    return f


def test_formula_y_tramos():
    assert a.cc_azzouz(1.25) == pytest.approx(0.40)
    assert [a.tramo(e) for e in (0.2, 0.35, 0.7, 1.49, 2.5, 12.0)] == [None, 0, 1, 2, 4, 4]


def test_filtros_de_muestras():
    f = [_fila(), _fila(), _fila(rem="YES"), _fila(pais="Greece or USA"), _fila(lugar=None), _fila(e0=0.3), _fila(cc=0), _fila(cc=0.5), _fila(cc=True)]
    assert len(a.filas_cc(f)) == 2                               # la copia exacta cuenta una vez


def test_una_zona_grande_no_pesa_mas_que_las_chicas():
    chicas = {("p", str(i)): [{"clase": 0, "y": 0.0}] * 3 for i in range(5)}
    chicas[("p", "grande")] = [{"clase": 0, "y": 5.0}] * 1000
    assert a.referencia(chicas)[0][1] == 0.0
    assert a.referencia(chicas, excluir=("p", "0"), min_zonas=6) == {}


def test_sin_diferencia_no_confirma_y_con_diferencia_grande_si():
    rng = np.random.default_rng(1)
    mundo = _mundo(rng)
    igual = a.analizar(a.filas_cc(mundo + _mundo(rng, 8, "Brazil")), {"brazil"}, True)
    lejos = a.analizar(a.filas_cc(mundo + _mundo(rng, 8, "Brazil", math.log(2.2))), {"brazil"}, True)
    assert a.veredicto_desfase(igual["contraste"]) == "NO_CONCLUYENTE" and a.veredicto_cobertura(igual["contraste"]) == "CONFIRMADA"
    assert a.veredicto_desfase(lejos["contraste"]) == "CONFIRMADA" and lejos["contraste"]["razon"] == pytest.approx(2.2, rel=0.3)
    assert a.veredicto_cobertura(lejos["contraste"]) == "EN_CONTRA"


def test_antes_de_medir_no_sale_ningun_resultado_de_sudamerica():
    """Cambiar todos los Cc de Brasil no cambia ni un número de la salida previa."""
    rng = np.random.default_rng(2)
    mundo, br = _mundo(rng), _mundo(rng, 8, "Brazil")
    otro = [(*f[:7], f[7] * 9.0, *f[8:]) for f in br]
    s1, s2 = (a.analizar(a.filas_cc(mundo + b), {"brazil"}, False) for b in (br, otro))
    assert s1 == s2 and "contraste" not in s1 and "por_zona" not in s1


def test_los_paises_de_sudamerica_no_entran_en_la_referencia():
    rng = np.random.default_rng(3)
    mundo = _mundo(rng)
    s1 = a.analizar(a.filas_cc(mundo), {"brazil"}, False)["referencia"]
    s2 = a.analizar(a.filas_cc(mundo + _mundo(rng, 8, "Colombia", 3.0)), {"brazil"}, False)["referencia"]
    assert s1 == s2


def test_cortes_de_los_veredictos():
    assert a.veredicto_desfase({"p": 0.01, "razon": 1.1}) == "NO_CONCLUYENTE"
    assert a.veredicto_desfase({"p": 0.05, "razon": 1 / 1.3}) == "CONFIRMADA"
    assert a.veredicto_cobertura({"cobertura": 0.8, "p_cobertura": 0.01}) == "CONFIRMADA"
    assert a.veredicto_cobertura({"cobertura": 0.7, "p_cobertura": 0.2}) == "NO_CONCLUYENTE"


def test_lo_publicado_antes_de_medir_es_lo_que_dice_el_preregistro():
    d = json.loads((Path(a.__file__).parent / "arcillas_suramerica_mundo.json").read_text(encoding="utf-8"))
    cc, su = d["compresibilidad"], d["resistencia"]
    assert (len(cc["zonas_objetivo"]), len(su["zonas_objetivo"])) == (8, 7)
    assert (cc["zonas_mundo"], su["zonas_mundo"]) == (130, 153)
    assert cc["potencia"]["potencia"]["1.35"] >= 0.8 > cc["potencia"]["potencia"]["1.2"]


def test_rejilla_distingue_puntos_leidos_de_una_grafica():
    from arcillas_suramerica_calidad import parte_en_rejilla
    rng = np.random.default_rng(4)
    assert parte_en_rejilla([k / 236 for k in range(90, 400)]) == 1.0
    assert parte_en_rejilla(rng.uniform(0.4, 3, 5000)) == pytest.approx(0.04, abs=0.015)


def test_veredictos_publicados_salen_de_las_reglas():
    base = Path(a.__file__).parent
    d = json.loads((base / "arcillas_suramerica_resultados.json").read_text(encoding="utf-8"))
    antes = json.loads((base / "arcillas_suramerica_mundo.json").read_text(encoding="utf-8"))
    cc, su = d["compresibilidad"], d["resistencia"]
    assert d["veredictos"] == {"H1": a.veredicto_desfase(cc["contraste"]), "H2": a.veredicto_cobertura(cc["contraste"]), "H3": a.veredicto_desfase(su["contraste"])}
    assert d["veredictos"] == {"H1": "CONFIRMADA", "H2": "NO_CONCLUYENTE", "H3": "NO_CONCLUYENTE"}
    for k in ("compresibilidad", "resistencia"):                 # la referencia es la publicada antes de medir
        assert d[k]["referencia"] == antes[k]["referencia"] and d[k]["zonas_objetivo"] == antes[k]["zonas_objetivo"]
