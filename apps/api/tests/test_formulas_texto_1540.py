"""Las fórmulas LaTeX del modelo se leen como texto en la web (#1540)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "packages", "structai"))
from formulas_texto import a_texto  # noqa: E402


@pytest.mark.parametrize("latex,texto", [
    # Salida real del modelo para vigas DES.
    (r"\[ \rho_{\min}= \max\!\left( \;0.25\,\frac{\sqrt{f'_{c}}}{f_{y}}\;,\;\frac{1.4}{f_{y}}\;\right) \]", "ρmín= máx( 0.25 √f'c/fy , 1.4/fy )"),
    (r"donde \(f'_{c}\) está en MPa", "donde f'c está en MPa"),
    (r"\(\displaystyle \frac{a+b}{c \cdot d}\)", "(a+b)/(c · d)"),
    (r"\(x^{2} \le 10^{-3}\)", "x² ≤ 10⁻³"),
    (r"$$\sigma = \frac{P}{A}$$", "σ = P/A"),
])
def test_convierte(latex, texto):
    assert a_texto(latex) == texto


@pytest.mark.parametrize("t", ["El tubo cuesta $59.900 y el otro $80.000", "ρ ≥ 0,01 y ρ ≤ 0,04", "", r"ruta C:\frac\left",
                               r"\( \comandoraro{x} \)", r"\[ a = b"])
def test_no_toca_lo_que_no_es_formula_o_no_entiende(t):
    assert a_texto(t) == t


def test_no_cambia_el_sentido_de_una_fraccion_anidada():
    assert a_texto(r"\(\frac{1}{\frac{a}{b}}\)") == "1/(a/b)"
    assert a_texto(r"\(\frac{\frac{a}{b}}{c}\)") == "(a/b)/c"


def test_saltos_y_subindices_de_la_respuesta_real_de_muros_y_columnas():
    # Captura de producción del 2026-12-24.
    assert a_texto("| Vertical | • 0,0012 fy.<br>• 0,0015 otra |") == "| Vertical | • 0,0012 fy. • 0,0015 otra |"
    assert a_texto("uno<br/>dos") == "uno\ndos"
    assert a_texto("Mínimo: 0.01·A_g, razón A_s/A_g") == "Mínimo: 0.01·Ag, razón As/Ag"


@pytest.mark.parametrize("t", ["motor_apu y V_max_total", "https://x.co/A_b", "x_y_z y C_as.pdf"])
def test_no_toca_nombres_con_guion_bajo(t):
    assert a_texto(t) == t


def test_simbolos_del_titulo_c():
    from formulas_texto import simbolos_de_norma as s
    assert s("NSR-10 Título C — Concreto", "con yf no menor, yt f y cf ′") == "con fy no menor, fyt y f′c"
    assert s("NSR-10 Título F", "yf") == "yf" and s(None, None) is None
