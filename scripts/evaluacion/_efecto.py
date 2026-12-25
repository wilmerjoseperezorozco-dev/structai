"""Tamaño de efecto de las fases 3a, 3b, 3c y 4b, con una sola convención de signo (#880).

`rank_biserial(x, y)` devuelve (U de x, p, r) con r > 0 si x tiende a ser MAYOR que y, la dirección de
`alternative="greater"`. Las cuatro fases tenían su propia copia con el signo invertido; ver FE_DE_ERRATAS_880.md.
"""
from __future__ import annotations

import sys
from pathlib import Path

from scipy.stats import mannwhitneyu

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "packages" / "eval-stats" / "src"))
from estadistica import rango_biserial  # noqa: E402


def rank_biserial(x, y, alternative="two-sided"):
    u, p = mannwhitneyu(x, y, alternative=alternative)
    return u, p, rango_biserial(x, y)
