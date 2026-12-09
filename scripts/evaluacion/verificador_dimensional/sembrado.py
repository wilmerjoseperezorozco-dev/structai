"""Evaluación preliminar del verificador dimensional (#577) con errores sembrados.

**No es** el criterio preregistrado del issue, que exige 200 respuestas reales etiquetadas a mano. Este
script solo sirve para medir el detector en un caso controlado antes de esa etiquetación. Las frases son
sintéticas, y por eso los números que da son un techo optimista.

Para cada contexto con cantidades conocidas genera:
  - respuestas correctas: la misma cantidad, en su unidad o convertida (kgf/cm², tf·m, psi, kN/m²);
  - respuestas con error sembrado de tres tipos: símbolo con dimensión equivocada, mismo número con otra
    dimensión y mismo número con otro prefijo.
Mide precisión y recall de los hallazgos «graves».

Uso: python sembrado.py [--n 100] [--semilla 577]
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "packages" / "construdata"))
from verificador_dimensional import verificar  # noqa: E402

G = 9.80665
# (símbolo, valor, unidad SI de escritura, conversiones correctas, unidad de otra dimensión, otro prefijo)
MAGNITUDES = [
    ("f'c", lambda r: r.choice([21, 24, 28, 35, 42]), "MPa",
     [("kgf/cm²", 1e6 / (G * 1e4)), ("psi", 1e6 / 6894.757), ("kN/m²", 1e3)], "kN", "kPa"),
    ("fy", lambda r: r.choice([420, 280, 520]), "MPa", [("kgf/cm²", 1e6 / (G * 1e4))], "kN", "kPa"),
    ("Vu", lambda r: r.randrange(50, 900, 5), "kN", [("tf", 1e3 / (1e3 * G)), ("N", 1e3)], "kN·m", "MN"),
    ("Pu", lambda r: r.randrange(300, 4000, 10), "kN", [("tf", 1e3 / (1e3 * G))], "kN/m", "MN"),
    ("Mu", lambda r: r.randrange(40, 800, 5), "kN·m", [("tf·m", 1e3 / (1e3 * G)), ("N·m", 1e3)], "kN", "N·m"),
    ("qa", lambda r: r.randrange(80, 400, 10), "kPa", [("kN/m²", 1.0), ("tf/m²", 1e3 / (1e3 * G))], "kN", "MPa"),
]


def _fmt(x: float) -> str:
    return f"{x:.1f}".replace(".", ",") if abs(x - round(x)) > 1e-9 else str(int(round(x)))


def generar(n: int, semilla: int) -> list[tuple[str, str, bool]]:
    r = random.Random(semilla)
    casos = []
    for _ in range(n):
        sim, gen, uni, convs, otra_dim, otro_pref = r.choice(MAGNITUDES)
        v = gen(r)
        contexto = f"Según la norma, el valor de diseño es {sim} = {v} {uni}."
        if r.random() < 0.5:   # correcta
            if r.random() < 0.5:
                casos.append((contexto, f"Se toma {sim} = {_fmt(v)} {uni}.", False))
            else:
                u2, f = r.choice(convs)
                casos.append((contexto, f"Se toma {sim} = {_fmt(v * f)} {u2}.", False))
        else:                  # error sembrado
            tipo = r.choice(["dimension", "otra_dimension_sin_simbolo", "prefijo"])
            if tipo == "dimension":
                casos.append((contexto, f"Se toma {sim} = {_fmt(v)} {otra_dim}.", True))
            elif tipo == "otra_dimension_sin_simbolo":
                casos.append((contexto, f"El resultado es {_fmt(v)} {otra_dim}.", True))
            else:
                casos.append((contexto, f"Se toma {sim} = {_fmt(v)} {otro_pref}.", True))
    return casos


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--semilla", type=int, default=577)
    a = ap.parse_args()
    vp = fp = fn = vn = 0
    fallos = []
    for ctx, resp, es_error in generar(a.n, a.semilla):
        marca = bool(verificar(resp, ctx).graves)
        vp += marca and es_error
        fp += marca and not es_error
        fn += (not marca) and es_error
        vn += (not marca) and not es_error
        if marca != es_error and len(fallos) < 10:
            fallos.append((resp, ctx, es_error))
    prec = vp / (vp + fp) if vp + fp else float("nan")
    rec = vp / (vp + fn) if vp + fn else float("nan")
    print(f"n={a.n} VP={vp} FP={fp} FN={fn} VN={vn}  precisión={prec:.3f}  recall={rec:.3f}")
    print("(errores sembrados en frases sintéticas: techo optimista, no el criterio preregistrado de #577)")
    for resp, ctx, es_error in fallos:
        print(f"  {'FN' if es_error else 'FP'}: {resp!r}  | contexto: {ctx!r}")


if __name__ == "__main__":
    main()
