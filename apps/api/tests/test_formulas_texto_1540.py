"""Las fórmulas LaTeX del modelo se leen como texto en la web (#1540)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "packages", "structai"))
from formulas_texto import a_texto  # noqa: E402


@pytest.mark.parametrize("latex,texto", [
    # Salida real del modelo para vigas DES.
    (r"\[ \rho_{\min}= \max\!\left( \;0.25\,\frac{\sqrt{f'_{c}}}{f_{y}}\;,\;\frac{1.4}{f_{y}}\;\right) \]", "ρ_mín= máx( 0.25 √f'_c/f_y , 1.4/f_y )"),
    (r"donde \(f'_{c}\) está en MPa", "donde f'_c está en MPa"),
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
