"""Verificación del nudo viga-columna DES con NSR-10 C.21.7 para /estructural/analizar-nudo (#418 F3c).

Reemplaza a `chequeo_nsr10_nudo`, que tomaba como demanda la carga tributaria de una columna y como capacidad
φ·mín(Vc + Vs; 1,7·√f'c·b·h) con φ = 0,75 (resistencia a cortante de un elemento, C.11). Ahora usa el motor de nudo de
motor-concreto, el mismo del orquestador:
  - cortante: Vu de C.21.7.2.1 con 1,25·fy·As de las vigas menos Vcol; φVn = 0,85·γ·√f'c·Aj (C.21.7.4.1, C.9.3.4(c));
  - refuerzo transversal: C.21.7.3 (remite a C.21.6.4.2/.3/.4(b)/.7), con la mitad de Ash y s ≤ 150 mm cuando el nudo
    está confinado en las cuatro caras (C.21.7.3.2).
En DMO (#516) no hay chequeo de cortante: C.21.3.5.12 remite a C.11.10.2 (Av,min de C.11-13 en la altura de la viga más
alta). En nudos exteriores (sin viga del otro lado) se verifica el anclaje con gancho de 90° de las barras de la viga:
C.21.7.5.1 en DES y C.12.5 en DMO (#516).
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
    h_viga: float                 # mm, viga menos alta en DES (C.21.7.3); la más alta en DMO (C.11.10.2)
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
    dia_viga: str = "6"           # número de la barra longitudinal de la viga (anclaje con gancho, #516)
    # #559 N-03: geometría de las vigas en las cuatro caras para clasificar el confinamiento (C.21.7.4.1, regla de 3/4).
    # None = no llega viga a esa cara; sin vigas ortogonales esas caras cuentan como no confinadas.
    bw_otro_lado: Optional[float] = None      # mm, viga de la misma dirección al otro lado (nudo interior)
    bw_ortogonal_1: Optional[float] = None    # mm, vigas de la dirección ortogonal (llegan a las caras de ancho hc)
    bw_ortogonal_2: Optional[float] = None
    confinamiento: Optional[str] = None       # opcional: solo se acepta si no supera lo que demuestra la geometría

    def vigas(self, nd):
        return nd.VigasNudo(paralela_1=self.bw, paralela_2=self.bw_otro_lado,
                            ortogonal_1=self.bw_ortogonal_1, ortogonal_2=self.bw_ortogonal_2)


def _verifs(vs) -> list[dict]:
    return [{"nombre": v.nombre, "demanda": round(float(v.demanda), 2), "capacidad": round(float(v.capacidad), 2),
             "unidad": v.unidad, "cumple": bool(v.cumple), "norma": v.norma} for v in vs]


def verificar_nudo(e: EntradaNudo, nivel: str = "DES") -> dict:
    """DES: cortante (C.21.7.4.1) y refuerzo transversal (C.21.7.3). DMO: refuerzo transversal (C.21.3.5.12 → C.11.10.2).
    Ambos: anclaje con gancho en el nudo exterior (C.21.7.5.1 / C.12.5). ValueError si una entrada no es válida."""
    # #418: el cero solo quiere decir «no hay viga» en el otro lado; en la viga que sí llega, un nudo sin acero daba Vu = 0 y pasaba
    if not (e.as_neg_izq > 0 and e.as_pos_izq > 0):
        raise ValueError("as_neg_izq y as_pos_izq deben ser mayores que cero: son el refuerzo de la viga que llega al nudo. Sin ese "
                         "dato no se puede verificar (para un nudo exterior deje en cero as_neg_der y as_pos_der)")
    if (e.as_neg_der > 0) != (e.as_pos_der > 0):
        raise ValueError("as_neg_der y as_pos_der van juntos: la viga del otro lado tiene acero arriba y abajo, o no hay viga (los dos "
                         "en cero)")
    nd = _nudo_mod()
    if nivel == "DES":
        vigas = e.vigas(nd)
        c = nd.chequear_nudo(nivel=nivel, fc=e.fc, fy=e.fy, hc=e.hc, bc=e.bc, bw=e.bw, vigas=vigas,
                             confinamiento=e.confinamiento,
                             as_neg_izq=e.as_neg_izq, as_pos_izq=e.as_pos_izq, as_neg_der=e.as_neg_der,
                             as_pos_der=e.as_pos_der, vcol_n=e.vcol_kn * 1000.0, x=e.x_mm)
        bw_max = max(x for x in (e.bw, e.bw_otro_lado, e.bw_ortogonal_1, e.bw_ortogonal_2) if x is not None)
        r = nd.refuerzo_transversal_nudo(nivel=nivel, h=e.hc, b=e.bc, n_cara=e.n_cara, dia=e.dia_col,
                                         estribo=e.estribo_col, fc=e.fc, fyt=e.fyt, h_viga_min=e.h_viga,
                                         cuatro_caras=nd.caras_confinadas(e.hc, e.bc, vigas).n == 4, bw_max=bw_max,
                                         recubrimiento=e.recubrimiento, vigas=vigas)
    elif nivel == "DMO":
        c = None
        r = nd.refuerzo_transversal_nudo_dmo(h=e.hc, b=e.bc, n_cara=e.n_cara, dia=e.dia_col, estribo=e.estribo_col,
                                             fc=e.fc, fyt=e.fyt, h_viga_max=e.h_viga)
    else:
        raise ValueError(f"capacidad '{nivel}' no válida: los nudos se verifican en DES (C.21.7) y DMO (C.21.3.5.12)")
    exterior = e.as_neg_der == 0 and e.as_pos_der == 0
    a = (nd.anclaje_gancho_nudo(nivel=nivel, dia=e.dia_viga, fy=e.fy, fc=e.fc, hc=e.hc, recubrimiento=e.recubrimiento)
         if exterior else None)
    partes = [r.cumple] + ([c.cumple] if c else []) + ([a.cumple] if a else [])
    return {
        "nivel": nivel,
        "Vu_nudo_kN": round(c.vu_n / 1000, 2) if c else None,
        "phi_Vn_kN": round(c.phi_vn_n / 1000, 2) if c else None,
        "gamma": c.gamma if c else None,
        "bj_mm": round(c.bj_mm, 1) if c else None,
        "Aj_mm2": round(c.aj_mm2, 0) if c else None,
        "utilizacion": round(c.utilizacion, 4) if c else None,
        "cumple_cortante": bool(c.cumple) if c else None,
        "s_nudo_mm": r.s_mm,
        "juegos_en_nudo": r.n_juegos,
        "Ash_req_mm2": round(r.ash_req_mm2, 1),
        "Ash_prov_mm2": round(r.ash_prov_mm2, 1),
        "refuerzo_reducido_c21732": r.reducido,
        "cumple_refuerzo": bool(r.cumple),
        "verificaciones_refuerzo": _verifs(r.verificaciones),
        "ldh_gancho_mm": round(a.ldh_mm, 1) if a else None,
        "disponible_gancho_mm": round(a.disponible_mm, 1) if a else None,
        "cumple_anclaje": bool(a.cumple) if a else None,
        "cumple": bool(all(partes)),
    }
