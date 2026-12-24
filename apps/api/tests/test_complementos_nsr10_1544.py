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
import rag_multi_norma as r  # noqa: E402

C = "NSR-10 Título C"


def test_cada_formula_guardada_esta_bien_formada():
    fs = [f for v in k.formulas().values() for f in v]
    assert len(fs) >= 340 and all(fp.bien_formada(re.sub(r" \([BCF]-?\w*[.\-][\d.\-]+\)$", "", f)) for f in fs)
    assert not [f for f in fs if re.search(r"[⎛⎜⎝⎞⎟⎠]|\.\.|\blg\b", f)]


@pytest.mark.parametrize("numeral, trozo", [
    ("C.11.11.7.3", "0.33·λ·√f'c"), ("C.11.9.9.4", "0.5·(2.5 − (hw/ℓw))·(ρt − 0.0025)"), ("C.13.5.3.2", "√(b1/b2)"),
    ("C.21.6.4.4", "0.09·((sbc·f'c)/fyt)"), ("C.21.7.4.1", "1.2·√f'c·Aj"), ("F.4.2.1.1.2", "⁴√(100·cf/d)"),
])
def test_formulas_que_la_medicion_encontro_rotas(numeral, trozo):
    assert any(trozo in f for f in k.formulas()[numeral])


def test_la_nota_va_con_su_articulo_y_no_con_uno_citado():
    n = k.notas(C, "C.11.11.7.3", "C.11.11.7.3 — La suma no debe exceder φ0.33λ f'c (véase C.11.2.1.1).", 1500)
    assert "φ·0.33·λ·√f'c" in n and "C.11.2.1.1" not in n
    assert k.notas(C, "C.11.11.7.3", "C.11.11.7.3 — límite", 20) == "" and k.notas("CCP-14", "C.11.11.7.3", "C.11.11.7.3 — x", 1500) == ""
    assert k.notas(C, "C.11.1.1", "C.11.1.1 — Vn = Vc + Vs", 1500) == ""                        # ya estaba bien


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

