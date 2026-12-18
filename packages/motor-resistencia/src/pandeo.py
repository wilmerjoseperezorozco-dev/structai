"""Pandeo de columnas (#1239 F3) enlazado con motor-deformacion (column_theory: Euler y parábola de Johnson).

K teórico de la ecuación EI·v'' + P·v = 0 con cada par de condiciones de borde; esbeltez preferible KL/r ≤ 200
(NSR-10 F.2.5.2).
"""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

from .schemas import AbstencionResistencia
from .schemas_f3 import SolicitudPandeo, ValorPandeo

_ruta = Path(__file__).resolve().parents[2] / "motor-deformacion" / "src" / "column_theory.py"
_spec = importlib.util.spec_from_file_location("motor_deformacion_column_theory", _ruta)
column_theory = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = column_theory
_spec.loader.exec_module(column_theory)

K_TEORICO = {"articulado_articulado": 1.0, "empotrado_libre": 2.0, "empotrado_articulado": 0.6992,
             "empotrado_empotrado": 0.5}
ESBELTEZ_LIMITE = 200.0


def resolver(s: SolicitudPandeo) -> ValorPandeo:
    K = K_TEORICO[s.apoyos]
    L = s.longitud_m * 1e3
    P = (s.p_kn or 0.0) * 1e3
    res = column_theory.analizar_columna(P_aplicada=P, E=s.e_mpa, I=s.inercia_mm4, A=s.area_mm2, fy=s.fy_mpa, K=K, L=L)
    r = math.sqrt(s.inercia_mm4 / s.area_mm2)
    pcr_kn = res.carga_critica / 1e3
    euler = column_theory.carga_critica_euler(s.e_mpa, s.inercia_mm4, K, L) / 1e3
    pasos = [f"K = {K:g} ({s.apoyos.replace('_', '-')}), r = √(I/A) = {r:.4g} mm, KL/r = {res.esbeltez:.4g}.",
             f"Esbeltez de transición λc = π√(2E/fy) = {res.esbeltez_transicion:.4g}.",
             (f"KL/r > λc: pandeo elástico (Euler) σcr = π²E/(KL/r)² = {res.esfuerzo_critico:.4g} MPa."
              if res.regimen == "euler" else
              f"KL/r ≤ λc: pandeo inelástico (Johnson) σcr = fy[1 − fy(KL/r)²/(4π²E)] = {res.esfuerzo_critico:.4g} MPa "
              f"(Euler daría {euler:.4g} kN)."),
             f"Pcr = σcr·A = {pcr_kn:.4g} kN."]
    excede = res.esbeltez > ESBELTEZ_LIMITE
    if excede:
        pasos.append(f"KL/r = {res.esbeltez:.4g} > 200: NSR-10 F.2.5.2 recomienda no pasar de 200 en miembros a compresión.")
    base = dict(k=K, radio_giro_mm=r, esbeltez=res.esbeltez, esbeltez_transicion=res.esbeltez_transicion,
                excede_esbeltez_200=excede, regimen=res.regimen, esfuerzo_critico_mpa=res.esfuerzo_critico,
                carga_critica_kn=pcr_kn)
    if s.p_kn is None:
        return ValorPandeo(**base, pasos=pasos)
    if P >= res.carga_critica:
        expl = f"P = {s.p_kn:g} kN ≥ Pcr = {pcr_kn:.4g} kN: la columna pandea."
        return ValorPandeo(**base, abstencion=AbstencionResistencia(
            regla="pandeo", motivo=expl, que_hacer="Aumente la inercia, arriostre o acorte la longitud no arriostrada."),
            pasos=pasos + [expl])
    fa = res.factor_amplificacion
    pasos.append(f"FS = Pcr/P = {res.factor_seguridad:.4g}; amplificación de segundo orden 1/(1 − P/Pcr) = {fa:.4g}.")
    sv = None
    if s.momento_knm is not None:
        sv, _ = column_theory.esfuerzo_combinado_viga_columna(P, s.area_mm2, s.momento_knm * 1e6, s.modulo_s_mm3,
                                                              res.carga_critica)
        pasos.append(f"Viga-columna: σ = P/A + M·amplificación/S = {sv:.4g} MPa.")
    return ValorPandeo(**base, factor_seguridad=res.factor_seguridad, factor_amplificacion=fa,
                       sigma_viga_columna_mpa=sv, pasos=pasos)
