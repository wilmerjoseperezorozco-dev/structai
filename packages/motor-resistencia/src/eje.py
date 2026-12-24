"""Ejes en torsión por tramos (#1239 F3): empotrado-libre o empotrado-empotrado (hiperestático por compatibilidad).

Mismo método que la barra axial: φi = Ti·Li/(Gi·Ji); con dos empotramientos Σφi = 0 fija el par reactivo.
"""
from __future__ import annotations

import math

from . import torsion_rectangular
from .schemas import AbstencionResistencia
from .schemas_f3 import SolicitudEje, TramoEjeSalida, ValorEje


def _jr(sec):
    """(J, c) con τmáx = T·c/J."""
    if sec.tipo == "rectangular_maciza":
        b, t = max(sec.b_mm, sec.h_mm), min(sec.b_mm, sec.h_mm)
        beta, _, k = torsion_rectangular.coeficientes(b, t)
        return beta * b * t ** 3, k * t
    if sec.tipo == "circular_maciza":
        return math.pi * sec.d_mm ** 4 / 32, sec.d_mm / 2
    return math.pi * (sec.d_ext_mm ** 4 - sec.d_int_mm ** 4) / 32, sec.d_ext_mm / 2


def resolver(s: SolicitudEje) -> ValorEje:
    n = len(s.tramos)
    if any(p.nudo > n for p in s.pares):
        raise ValueError(f"Hay pares en nudos que no existen: los nudos van de 1 a {n}")
    t0 = [sum(p.t_knm for p in s.pares if p.nudo > i) for i in range(n)]
    jr = [_jr(t.seccion) for t in s.tramos]
    flex = [t.longitud_m * 1e3 * 1e6 / (t.g_mpa * j) for t, (j, _) in zip(s.tramos, jr)]   # rad por kN·m
    libre = sum(f * x for f, x in zip(flex, t0))
    hip = s.apoyos == "empotrado_empotrado"
    pasos = [f"Flexibilidades L/(GJ) = {', '.join(f'{f:.4g}' for f in flex)} rad/(kN·m).",
             f"Con el extremo derecho libre: T = {', '.join(f'{x:.4g}' for x in t0)} kN·m; giro final {libre:.6g} rad."]
    r = -libre / sum(flex) if hip else 0.0
    if hip:
        pasos.append(f"Compatibilidad: {libre:.6g} + R·{sum(flex):.6g} = 0 → R = {r:.4g} kN·m.")
    T = [x + r for x in t0]
    salida, giros, phi = [], [0.0], 0.0
    for i, (t, Ti, f, (j, rad)) in enumerate(zip(s.tramos, T, flex, jr)):
        tau = abs(Ti) * 1e6 * rad / j
        phi += Ti * f
        giros.append(phi)
        salida.append(TramoEjeSalida(tramo=i, torsor_knm=Ti, tau_max_mpa=tau, giro_rad=Ti * f))
        if t.tau_fluencia_mpa is not None and tau > t.tau_fluencia_mpa:
            expl = f"Tramo {i}: τ = {tau:.4g} MPa supera τy = {t.tau_fluencia_mpa:g} MPa."
            return ValorEje(hiperestatico=hip, abstencion=AbstencionResistencia(
                regla="fuera_rango_elastico", motivo=expl, que_hacer="Aumente el diámetro o use torsión plástica."),
                pasos=pasos + [expl])
    total = sum(p.t_knm for p in s.pares)
    r_izq = -(total + r)
    res_eq = r_izq + total + r
    res_c = giros[-1] if hip else 0.0
    if abs(res_c) > 1e-9 * max(abs(libre), 1e-12) and abs(res_c) > 1e-15:
        raise ValueError("Abstención: la compatibilidad no cierra")
    pasos += [f"Tramo {x.tramo}: T = {x.torsor_knm:.4g} kN·m, τmáx = {x.tau_max_mpa:.4g} MPa, φ = {x.giro_rad:.4g} rad"
              for x in salida]
    return ValorEje(hiperestatico=hip, tramos=salida, giros_nudos_rad=giros, reaccion_izquierda_knm=r_izq,
                    reaccion_derecha_knm=r if hip else None, residuo_equilibrio_knm=res_eq,
                    residuo_compatibilidad_rad=res_c, pasos=pasos)
