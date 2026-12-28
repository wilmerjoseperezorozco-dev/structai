"""Fórmulas oficiales, artículos ausentes y vigencia que se agregan al leer la NSR-10 (#1544). Sin base ni modelo."""
import re
import sys
from pathlib import Path

import pytest

_RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_RAIZ / "packages" / "structai"))
sys.path.insert(0, str(_RAIZ / "scripts" / "ingesta" / "nsr10"))
import articulos_fijos  # noqa: E402
import complementos_nsr10 as k  # noqa: E402
import formulas_pdf as fp  # noqa: E402
import formulas_revisadas as rev  # noqa: E402
import rag_multi_norma as r  # noqa: E402

C = "NSR-10 Título C"


def test_cada_formula_guardada_esta_bien_formada():
    fs = [f for v in k.formulas().values() for f in v]
    assert len(fs) >= 1700
    assert not [f for f in fs if (f.count("("), f.count("[")) != (f.count(")"), f.count("]"))]
    a_mano = {f for v in rev.A_MANO.values() for f in v} | {c for v in rev.CORRECCIONES.values() for c in v.values()}                         # escritas mirando la página; algunas llevan palabras
    assert not [f for f in fs if f not in a_mano and not fp.bien_formada(f)]
    assert not [f for f in fs if re.search(r"[⎛⎜⎝⎞⎟⎠]|\.\.|\blg\b", f)]


@pytest.mark.parametrize("numeral, trozo", [
    ("C.11.11.7.3", "0.33·λ·√f'c"), ("C.11.9.9.4", "0.5·(2.5 − (hw/ℓw))·(ρt − 0.0025)"), ("C.13.5.3.2", "√(b1/b2)"),
    ("C.21.6.4.4", "0.09·((sbc·f'c)/fyt)"), ("C.21.7.4.1", "1.2·√f'c·Aj"), ("F.4.2.1.1.2", "(0.061·t·d·E/fav)^(1/2)·(100·cf/d)^(1/4)"),
    ("A.12.3.3", "Sad = 3.0·Ad"), ("A.12.3.2", "Ad·(1.0 + 8·T)"), ("A.2.6.3.1", "0.62Aa·Fa·I·T²"), ("A.3.6.7.1", "δmax/(1.2·δprom)"),
    ("B.4.5.1", "0.25 + (4.6/√Ai)"), ("B.6.5.8.1", "^0.63"), ("D.5.8.4.2", "0.33 − 0.13·Mu/(Vu·d)"), ("D.3.7.5", "≤ 0.8·f'cu"),
    ("E.3.6.4", "Mo·Ap/t"), ("G.4.3.6", "Cp·F*c"), ("G.3.3.4.3", "(FbE/F*b)/0.95"), ("H.4.7.2", "0.35 − (2·Su/PA)"),
    ("J.3.5.4.3", "14.74·(W/P)^0.7"), ("K.4.2.8.6.1", "(hp·c2)/(bp·c1)"),
    ("F.2.5.3", "[0.658^(Fy/Fe)]·Fy"), ("F.2.4.3", "1 − x̄/ℓ"), ("F.2.10.10.2", "(5k + ℓb)·Fyw·tw"), ("F.2.6.10.3", "√(Fy/E)"),
    ("F.2.7.6", "(D/t)^(5/4)"), ("F.4.3.4.1", "[0.658^(λc²)]·Fy"), ("F.4.3.3.7.1", "25t·[0.0024·(Lst/t) + 0.72]"),
    ("F.4.2.5.1.1", "(1 + γ·(n + 1))^(1/4)"), ("F.5.4.3.3", "(25·y1/(po·y2))^(1/2)"), ("F.3.6.3.5.2", "imprime 1.5"),
    ("F.2.5.7.1", "0.69E/(Fy·(b/t)²)"), ("F.2.22.2.1", "π²·EI*/(K1·L)²"), ("F.2.20.3.2.1", "βT/(1 − βT/βsec)"), ("F.2.21.3.2", "2.1·(Δ/L)·Yil"), ("F.2.10.8", "·A1·√(A2/A1)"),
    ("F.2.9.8.3.3", "^(5/3) ≤ 1.0"), ("C-D.5.2.4", "1/(1 + 2e'N/(3hef))"),
])
def test_formulas_que_la_medicion_encontro_rotas(numeral, trozo):
    assert any(trozo in f for f in k.formulas()[numeral])


def test_la_nota_va_con_su_articulo_y_no_con_uno_citado():
    n = k.notas(C, "C.11.11.7.3", "C.11.11.7.3 — La suma no debe exceder φ0.33λ f'c (véase C.11.2.1.1).", 1500)
    assert "φ·0.33·λ·√f'c" in n and "C.11.2.1.1" not in n
    assert k.notas(C, "C.11.11.7.3", "C.11.11.7.3 — límite", 20) == "" and k.notas("CCP-14", "C.11.11.7.3", "C.11.11.7.3 — x", 1500) == ""
    assert k.notas(C, "C.11.1.1", "C.11.1.1 — Vn = Vc + Vs", 1500) == ""                        # ya estaba bien


def test_las_descartadas_no_vuelven():
    datos = k.formulas()
    assert not [(n, f) for n, fs in rev.DESCARTADAS.items() for f in fs if f in datos.get(n, []) and f not in rev.A_MANO.get(n, [])]


def test_las_correcciones_del_titulo_f_se_aplican():
    datos = k.formulas()
    for n, c in rev.CORRECCIONES.items():
        for leida, buena in c.items():
            assert leida not in datos.get(n, []) or leida == buena, (n, leida)
            assert buena is None or buena in datos[n], (n, buena)


def test_la_norma_guardada_solo_con_la_letra_tambien_recibe_notas():
    """Unas 2000 filas dicen «A» en vez de «NSR-10 Título A»: se quedaban sin fórmulas y sin el aviso de los 2000 m²."""
    assert "2000 m²" in k.notas("A", "A.1.3.9", "A.1.3.9 — SUPERVISIÓN TÉCNICA", 1500)
    assert "Sad = 3.0·Ad" in k.notas("A", "A.12.3", "A.12.3.3 — Para períodos mayores", 1500)
    assert k.es_nsr10("C", "C") and not k.es_nsr10("C", "A") and not k.es_nsr10("NTC 121") and not k.es_nsr10(None)


def test_si_no_caben_todas_van_las_primeras():
    n = k.notas("NSR-10 Título D", "D.12.5.4", "D.12.5.4 — Esfuerzos admisibles", 300)
    assert "Fa = 0.20" in n and "0.84" not in n and len(n) <= 300


def test_supervision_tecnica_trae_el_umbral_vigente():
    n = k.notas("NSR-10 Título I", "I.1.2", "I.1.2.1 — área construida mayor de 3000 m²", 1500)
    assert "2000 m²" in n and "Ley 1796 de 2016" in n


@pytest.mark.parametrize("pregunta, numeral", [
    ("¿Qué φ se usa para momento negativo en una viga compuesta?", "F.2.9.3.2.2"),
    ("¿Cuándo se inspeccionan los agujeros de acceso con tintas penetrantes?", "F.2.14.5.5.3"),
    ("¿Cómo se reduce la presión interna si el edificio tiene gran volumen?", "B.6.5.11.1.1"),
])
def test_articulos_ausentes(pregunta, numeral, monkeypatch):
    monkeypatch.setattr(r, "_indice_local", lambda: None)
    monkeypatch.setattr(r, "_rerank_chunks", lambda q, c, n: c[:n])
    otro = r.ChunkResult("x", C, "C.1", "otro", 1.0)
    s = r._seleccionar_contexto(pregunta, [otro], 10)
    assert [c.seccion for c in s] == [numeral, "C.1"] and s[0].vigente


@pytest.mark.parametrize("pregunta", ["¿Momento negativo en una viga de concreto?", "¿Qué recubrimiento lleva una zapata?",
                                      "¿Cuánto cuesta un cilindro de gas?"])
def test_lo_demas_no_recibe_nada(pregunta):
    assert not k.ausentes_para(pregunta) and not k.guardados_para(pregunta)


def test_aceptacion_de_cilindros():
    assert k.guardados_para("¿Cuándo se acepta la resistencia según los ensayos de cilindros?") == ("C.5.6.3.3",)


def test_una_ecuacion_concreta_no_recibe_el_caso_general():
    p = "¿Cuál es la cuantía mínima vertical de un muro según la ecuación C.11-30?"
    assert articulos_fijos.completar(p, "respuesta") == "respuesta"
    assert "También aplica" in articulos_fijos.completar("¿Cuantía mínima de un muro?", "respuesta")


def test_reconstruccion_desde_la_geometria():
    """√(f'c) y una fracción escritas como las trae el PDF: símbolos sueltos con posición, y trazos."""
    a = lambda t, x0, y0, x1, y1, tam=10.0: fp.Atomo(t, x0, y0, x1, y1, tam, True)          # noqa: E731
    at = [a("s", 0, 20, 5, 30), a("=", 8, 20, 14, 30), a("280", 20, 10, 35, 20), a("f", 24, 27, 27, 37), a("s", 27, 32, 30, 40, 7.0)]
    assert fp.unir(fp.resolver(at, [], [(19, 24, 36)])) in ("s = 280/fs", "s = (280/fs)")

