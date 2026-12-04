"""Verificación del nudo viga-columna DES con NSR-10 C.21.7 para /estructural/analizar-nudo (#418 F3c).

Reemplaza a `chequeo_nsr10_nudo`, que tomaba como demanda la carga tributaria de una columna y como capacidad
φ·mín(Vc + Vs; 1,7·√f'c·b·h) con φ = 0,75 (resistencia a cortante de un elemento, C.11). Ahora usa el motor de nudo de
motor-concreto, el mismo del orquestador:
  - cortante: Vu de C.21.7.2.1 con 1,25·fy·As de las vigas menos Vcol; φVn = 0,85·γ·√f'c·Aj (C.21.7.4.1, C.9.3.4(c));
  - refuerzo transversal: C.21.7.3 (remite a C.21.6.4.2/.3/.4(b)/.7), con la mitad de Ash y s ≤ 150 mm cuando el nudo
    está confinado en las cuatro caras (C.21.7.3.2).
Solo DES: en DMO la NSR-10 remite a C.11.10 (C.21.3.5.12), que no está implementado.
"""
from __future__ import annotations

import importlib
import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

_ALIAS = "motor_concreto"


def _nudo_mod():
    if _ALIAS not in sys.modules:
        init = Path(__file__).resolve().parents[2] / "motor-concreto" / "src" / "__init__.py"
        spec = importlib.util.spec_from_file_location(_ALIAS, init, submodule_search_locations=[str(init.parent)])
        mod = importlib.util.module_from_spec(spec)
        sys.modules[_ALIAS] = mod
        spec.loader.exec_module(mod)
    return importlib.import_module(f"{_ALIAS}.nudo")


@dataclass(frozen=True)
class EntradaNudo:
    fc: float                     # MPa
    fy: float                     # MPa, refuerzo longitudinal de las vigas
    fyt: float                    # MPa, estribos de la columna
    hc: float                     # mm, dimensión de la columna paralela a la viga (profundidad del nudo)
    bc: float                     # mm, dimensión de la columna perpendicular a la viga
    bw: float                     # mm, ancho de la viga (la más ancha si hay varias)
    h_viga: float                 # mm, altura de la viga menos alta que llega al nudo
    confinamiento: str            # cuatro_caras | tres_caras_o_dos_opuestas | otro (C.21.7.4.1)
    as_neg_izq: float             # mm², acero superior de la viga a un lado
    as_pos_izq: float             # mm², acero inferior de la viga a ese lado
    as_neg_der: float = 0.0       # mm², viga del otro lado (0 = nudo exterior)
    as_pos_der: float = 0.0
    vcol_kn: float = 0.0          # cortante de la columna del análisis del ingeniero; 0 es el lado seguro
    x_mm: Optional[float] = None  # distancia del eje de la viga al lado de la columna; None = viga centrada
    n_cara: int = 4               # barras longitudinales de la columna por cara (una rama de estribo por barra)
    dia_col: str = "6"            # número de la barra longitudinal de la columna
    estribo_col: str = "3"        # número del estribo de la columna
    recubrimiento: float = 40.0   # mm, libre al estribo


def verificar_nudo(e: EntradaNudo, nivel: str = "DES") -> dict:
    """Cortante (C.21.7.4.1) y refuerzo transversal (C.21.7.3) del nudo. ValueError si una entrada no es válida."""
    nd = _nudo_mod()
    c = nd.chequear_nudo(nivel=nivel, fc=e.fc, fy=e.fy, hc=e.hc, bc=e.bc, bw=e.bw, confinamiento=e.confinamiento,
                         as_neg_izq=e.as_neg_izq, as_pos_izq=e.as_pos_izq, as_neg_der=e.as_neg_der,
                         as_pos_der=e.as_pos_der, vcol_n=e.vcol_kn * 1000.0, x=e.x_mm)
    r = nd.refuerzo_transversal_nudo(nivel=nivel, h=e.hc, b=e.bc, n_cara=e.n_cara, dia=e.dia_col, estribo=e.estribo_col,
                                     fc=e.fc, fyt=e.fyt, h_viga_min=e.h_viga,
                                     cuatro_caras=e.confinamiento == "cuatro_caras", bw_max=e.bw,
                                     recubrimiento=e.recubrimiento)
    return {
        "Vu_nudo_kN": round(c.vu_n / 1000, 2),
        "phi_Vn_kN": round(c.phi_vn_n / 1000, 2),
        "gamma": c.gamma,
        "bj_mm": round(c.bj_mm, 1),
        "Aj_mm2": round(c.aj_mm2, 0),
        "utilizacion": round(c.utilizacion, 4),
        "cumple_cortante": bool(c.cumple),
        "s_nudo_mm": r.s_mm,
        "juegos_en_nudo": r.n_juegos,
        "Ash_req_mm2": round(r.ash_req_mm2, 1),
        "Ash_prov_mm2": round(r.ash_prov_mm2, 1),
        "refuerzo_reducido_c21732": r.reducido,
        "cumple_refuerzo": bool(r.cumple),
        "verificaciones_refuerzo": [{"nombre": v.nombre, "demanda": round(float(v.demanda), 2),
                                     "capacidad": round(float(v.capacidad), 2), "unidad": v.unidad,
                                     "cumple": bool(v.cumple), "norma": v.norma} for v in r.verificaciones],
        "cumple": bool(c.cumple and r.cumple),
    }
