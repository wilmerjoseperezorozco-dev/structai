"""Factor de longitud efectiva K (#1239): casos ideales, valores recomendados y nomograma (G_A, G_B).

- Teórico: solución de EI·v'' + P·v = 0 con bordes ideales.
- Recomendado: valores de diseño de la literatura para bordes reales (empotramiento imperfecto), Comentario de
  AISC 360, Tabla C-A-7.1. No están en el texto de la NSR-10; se entregan como referencia, no como requisito.
- Nomograma (Jackson y Moreland): ecuaciones exactas del Comentario de AISC 360 (C-A-7-1 arriostrado, C-A-7-2
  desplazable), con G = Σ(EI/L)columnas / Σ(EI/L)vigas en cada extremo; se resuelven numéricamente.
NSR-10: K = 1,0 en pórticos arriostrados para acero (F.2.3.2, F.2.21.2.3a) y concreto (C.10.10.6.3); en concreto
desplazable K ≥ 1,0 (C.10.10.7.2).
"""
from __future__ import annotations

import math

# caso → (K teórico, K recomendado, desplazable)
CASOS = {
    "empotrado_empotrado": (0.5, 0.65, False),
    "empotrado_articulado": (0.6992, 0.80, False),
    "empotrado_guiado": (1.0, 1.2, True),         # base empotrada; arriba sin giro pero con traslación libre
    "articulado_articulado": (1.0, 1.0, False),
    "empotrado_libre": (2.0, 2.1, True),
    "articulado_guiado": (2.0, 2.0, True),         # base articulada; arriba sin giro pero con traslación libre
}


def _f_arriostrado(K, ga, gb):
    x = math.pi / K
    return ga * gb / 4 * x * x + (ga + gb) / 2 * (1 - x / math.tan(x)) + 2 * math.tan(x / 2) / x - 1


def _f_desplazable(K, ga, gb):
    x = math.pi / K
    return (ga * gb * x * x - 36) / (6 * (ga + gb)) - x / math.tan(x)


def _raiz(f, lo, hi, ga, gb):
    """Busca el cambio de signo continuo (sin cruzar las asíntotas de tan) y refina por bisección."""
    pasos = [lo + (hi - lo) * i / 6000 for i in range(1, 6000)]
    cerca = [lo + (hi - lo) * 10.0 ** (-e) for e in range(2, 10)] + [hi - (hi - lo) * 10.0 ** (-e) for e in range(2, 10)]
    ks = sorted(set(pasos + cerca))
    for a, b in zip(ks, ks[1:]):
        fa, fb = f(a, ga, gb), f(b, ga, gb)
        if fa * fb < 0 and abs(fa) < 1e4 and abs(fb) < 1e4:
            for _ in range(200):
                m = (a + b) / 2
                if fa * f(m, ga, gb) <= 0:
                    b = m
                else:
                    a, fa = m, f(m, ga, gb)
            return (a + b) / 2
    return None


def k_nomograma(ga: float, gb: float, desplazable: bool) -> tuple[float, float]:
    """(K exacto, K de las fórmulas aproximadas de Dumonteil 1992) para G_A, G_B ≥ 0."""
    ga, gb = max(ga, 1e-9), max(gb, 1e-9)
    if desplazable:
        k = _raiz(_f_desplazable, 1.0, 400.0, ga, gb)
        aprox = math.sqrt((1.6 * ga * gb + 4 * (ga + gb) + 7.5) / (ga + gb + 7.5))
        k = 1.0 if k is None and ga + gb < 1e-3 else k
    else:
        k = _raiz(_f_arriostrado, 0.5, 1.0, ga, gb)
        aprox = (3 * ga * gb + 1.4 * (ga + gb) + 0.64) / (3 * ga * gb + 2 * (ga + gb) + 1.28)
        if k is None:
            k = 0.5 if ga + gb < 1e-3 else 1.0
    if k is None:
        raise ValueError("El nomograma no converge para esos G")
    return k, aprox
