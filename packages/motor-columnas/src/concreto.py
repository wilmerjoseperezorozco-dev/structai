"""Columna de concreto reforzado a compresión con excentricidad mínima y esbeltez (#490 F1), sobre motor-concreto.

Reutiliza la curva de interacción de motor-concreto (C.10.2, C.10.3) y aplica a un elemento de pórtico sin
desplazamiento lateral:
  - φPn,max (C.10.3.6.2, factor del corpus de motor-concreto);
  - k·ℓu/r con r = 0,3h (C.10.10.1.2); sin magnificar si ≤ 22 (C.10.10.1); máximo 100 (motor-concreto);
  - δns = Cm/(1 − Pu/(0,75Pc)) con Cm = 1,0 y EI = 0,4EcIg/(1 + βdns) (C.10.10.6), sobre el momento mínimo
    Pu(15 + 0,03h) (C.10.10.6.5);
  - δns ≤ 1,4 (C.10.10.2.1), que motor-concreto todavía no aplica (#485): aquí sí, por seguridad.
La capacidad es el mayor Pu tal que todo Pu menor también cumple (barrido fino).
"""
from __future__ import annotations

import importlib
import importlib.util
import math
import os
import sys

import numpy as np

from .esquemas import ResultadoColumna

_RUTA = os.path.join(os.path.dirname(__file__), "..", "..", "motor-concreto", "src")
DELTA_NS_MAX = 1.4          # C.10.10.2.1


def _mc():
    """motor-concreto como paquete propio (las dos carpetas se llaman src)."""
    if "mc_src" not in sys.modules:
        spec = importlib.util.spec_from_file_location("mc_src", os.path.join(_RUTA, "__init__.py"),
                                                      submodule_search_locations=[_RUTA])
        mod = importlib.util.module_from_spec(spec)
        sys.modules["mc_src"] = mod
        spec.loader.exec_module(mod)
    return importlib.import_module("mc_src.columna")


def concreto(lado: float, n_cara: int, dia: str, fc: float, fy: float, k: float, l_mm: float, beta_dns: float,
             recubrimiento: float = 40.0) -> ResultadoColumna:
    """Mayor Pu (kN) que resiste una columna cuadrada con estribos, sin desplazamiento lateral."""
    col = _mc()
    if not 0 <= beta_dns <= 1:                 # C.10.10.6.2 admite 1,0: toda la carga es sostenida (#680)
        raise ValueError("βdns debe estar entre 0 y 1")
    for n, v in (("lado", lado), ("f'c", fc), ("fy", fy), ("K", k), ("L", l_mm)):
        if not (isinstance(v, (int, float)) and math.isfinite(v) and v > 0):
            raise ValueError(f"{n} debe ser positivo")
    sec = col.SeccionColumna(lado, lado, n_cara, dia, "3", recubrimiento)
    if not col.RHO_MIN <= sec.rho <= col.RHO_MAX:
        raise ValueError(f"cuantía {sec.rho:.4f} fuera de 1 % a 4 % (C.10.9.1)")
    klr = k * l_mm / (0.3 * lado)
    if klr > col.ESBELTEZ_MAX:
        raise ValueError(f"k·ℓu/r = {klr:.0f} > {col.ESBELTEZ_MAX:.0f}")
    cv = col.curva(lado, lado, n_cara, dia, "3", recubrimiento, fc, fy)
    ec = 4700.0 * math.sqrt(fc)
    ig = lado ** 4 / 12
    pc = math.pi ** 2 * 0.4 * ec * ig / (1 + beta_dns) / (k * l_mm) ** 2 / 1e3
    pu = np.linspace(cv.p_max_phi / 400, cv.p_max_phi, 400)
    if klr <= col.ESBELTEZ_SIN_EFECTO:
        dns = np.ones_like(pu)
    else:
        den = 1 - pu / (col.PHI_RIGIDEZ * pc)
        dns = np.where(den > 0, 1 / np.where(den > 0, den, 1), np.inf)
    mc = dns * pu * (15 + 0.03 * lado) / 1e3
    ok = (dns <= DELTA_NS_MAX) & (col.phi_mn_arr(cv, pu) >= mc - 1e-9)
    malos = np.flatnonzero(~ok)
    n_ok = malos[0] if malos.size else pu.size
    if n_ok == 0:
        raise ValueError("ningún Pu cumple: la sección es demasiado esbelta para su carga mínima")
    cap = float(pu[n_ok - 1])
    regimen = "sin_magnificar" if klr <= col.ESBELTEZ_SIN_EFECTO else "magnificada"
    gobierna = "φPn,max" if n_ok == pu.size else ("δns ≤ 1,4" if dns[n_ok] > DELTA_NS_MAX else "interacción con Mc")
    return ResultadoColumna(
        familia="concreto", base="LRFD", capacidad_kN=cap, phi=col.PHI_COMPRESION, pcr_euler_kN=pc,
        fraccion_euler=cap / pc, esbeltez=klr, esbeltez_maxima=col.ESBELTEZ_MAX, regimen=regimen,
        area_mm2=lado * lado, i_min_mm4=ig,
        numerales=["C.10.3.6.2", "C.10.9.1", "C.10.10.1", "C.10.10.2.1", "C.10.10.6", "C.10.10.6.5"],
        supuestos=["Compresión con excentricidad mínima; pórtico sin desplazamiento lateral (sin δs).",
                   f"Cm = 1,0; EI = 0,4EcIg/(1+βdns) con βdns = {beta_dns:.2f}; Pc con EI reducido (no es Euler de Ig).",
                   f"Estribo #3, recubrimiento {recubrimiento:.0f} mm, {4 * n_cara - 4} barras #{dia} (ρ = {sec.rho:.2%}).",
                   f"Gobierna: {gobierna}.",
                   "Se exige δns ≤ 1,4 (C.10.10.2.1), que motor-concreto aún no aplica (#485)."])
