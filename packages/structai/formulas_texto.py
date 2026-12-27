"""Pasa a texto simple las fórmulas LaTeX que escribe el modelo: la web las mostraba como código (#1540)."""
from __future__ import annotations

import re

_BLOQUE = re.compile(r"\\\[(.+?)\\\]|\\\((.+?)\\\)|\$\$(.+?)\$\$", re.DOTALL)
_SIMBOLOS = {
    "rho": "ρ", "phi": "φ", "varphi": "φ", "gamma": "γ", "sigma": "σ", "tau": "τ", "lambda": "λ", "varepsilon": "ε",
    "epsilon": "ε", "alpha": "α", "beta": "β", "delta": "δ", "Delta": "Δ", "mu": "μ", "theta": "θ", "psi": "ψ", "eta": "η",
    "omega": "ω", "Omega": "Ω", "Sigma": "Σ", "sum": "Σ", "pi": "π", "ell": "ℓ", "max": "máx", "min": "mín", "cdot": "·", "times": "×",
    "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "neq": "≠", "approx": "≈", "pm": "±", "infty": "∞", "prime": "′", "to": "→",
    "sin": "sen", "cos": "cos", "tan": "tan", "ln": "ln", "log": "log", "quad": " ", "qquad": " ", "%": "%",
}
_SIN_EFECTO = re.compile(r"\\(?:displaystyle|textstyle|left|right|[Bb]igg?[lr]?)(?![A-Za-z])|\\!")
_ENVOLTORIO = re.compile(r"\\(?:text|mathrm|mathbf|mathit|operatorname|boxed|textbf)\s*\{([^{}]*)\}")
_FRACCION = re.compile(r"\\[dt]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}")
_RAIZ = re.compile(r"\\sqrt\s*\{([^{}]*)\}")
_INDICE = re.compile(r"_\{([^{}]*)\}")
_EXPONENTE = re.compile(r"\^\{([^{}]*)\}")
_SUPER = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def _grupo(t: str) -> str:
    t = t.strip()
    return t if re.fullmatch(r"[^\s+\-·×/=]+", t) else f"({t})"


def _exponente(t: str) -> str:
    t = t.strip()
    return t.translate(_SUPER) if re.fullmatch(r"-?\d+", t) else f"^({t})"


def _formula(t: str) -> str:
    t = _SIN_EFECTO.sub("", t)
    t = re.sub(r"\\[,;: ]", " ", t)
    t = re.sub(r"\\([A-Za-z]+|%)", lambda m: _SIMBOLOS.get(m.group(1), m.group(0)), t)
    for _ in range(12):                                    # de adentro hacia afuera
        previo = t
        t = _INDICE.sub(lambda m: "_" + m.group(1).strip(), t)
        t = _EXPONENTE.sub(lambda m: _exponente(m.group(1)), t)
        t = _ENVOLTORIO.sub(r"\1", t)
        t = _RAIZ.sub(lambda m: "√" + _grupo(m.group(1)), t)
        t = _FRACCION.sub(lambda m: f"{_grupo(m.group(1))}/{_grupo(m.group(2))}", t)
        if t == previo:
            break
    t = re.sub(r"\^(\d)", lambda m: m.group(1).translate(_SUPER), t)
    return re.sub(r"\s+", " ", t).strip()


_SALTO = re.compile(r"\s*<br\s*/?>\s*", re.IGNORECASE)
_SUBINDICE_PLANO = re.compile(r"https?://\S+|(?<![\w.])([A-Zfbdhρφℓ]['′]?)_([a-zí]{1,3})(?!\w|\.\w)")
_EXTRACCION_C = ((re.compile(r"\byt f\b"), "fyt"), (re.compile(r"\byf\b"), "fy"), (re.compile(r"\bcf ?′"), "f′c"),
                 (re.compile(r"ρA\b"), "ρℓ"), (re.compile(r"\bt ρ"), "ρt"))   # cuantías vertical y horizontal de muros


def simbolos_de_norma(norma: str | None, texto: str | None) -> str | None:
    """El PDF del Título C se extrajo con los subíndices delante («yf» por fy, «cf ′» por f′c)."""
    if texto and ((norma or "") == "C" or (norma or "").startswith("NSR-10 Título C")):
        for patron, bien in _EXTRACCION_C:
            texto = patron.sub(bien, texto)
    return texto


def a_texto(respuesta: str) -> str:
    """Fórmulas LaTeX, saltos <br> y subíndices «A_s» a texto. Si algo de una fórmula no se entiende, queda como llegó."""
    def cambiar(m: re.Match) -> str:
        t = _formula(next(g for g in m.groups() if g is not None))
        return m.group(0) if re.search(r"[\\{}]", t) else t
    texto = _SUBINDICE_PLANO.sub(lambda m: m.group(1) + m.group(2) if m.group(1) else m.group(0), _BLOQUE.sub(cambiar, respuesta))
    # Dentro de una tabla Markdown un salto de línea la rompe: ahí el <br> pasa a espacio.
    return "\n".join(_SALTO.sub(" " if x.lstrip().startswith("|") else "\n", x) for x in texto.split("\n"))
