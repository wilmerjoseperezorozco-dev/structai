"""Torsión (#1239): ejes circulares macizos y huecos, pared delgada cerrada (Bredt) y abierta.

Circular: τ = T·r/J, J = π(D⁴ − d⁴)/32. Cerrada: q = T/(2Am), τ = q/t, J = 4Am²/Σ(L/t).
Abierta: J = Σ L·t³/3, τ = T·t/J. Giro φ = T·L/(G·J).
"""
from __future__ import annotations

import math

from .schemas import AbstencionResistencia, SolicitudTorsion, TramoTorsionSalida, ValorTorsion


def resolver(s: SolicitudTorsion) -> ValorTorsion:
    sec, T = s.seccion, s.t_knm * 1e6                       # N·mm
    L = s.longitud_m * 1e3
    q = None
    tramos = None
    if sec.tipo == "circular_maciza":
        J = math.pi * sec.d_mm ** 4 / 32
        tau = abs(T) * sec.d_mm / 2 / J
        pasos = [f"J = πd⁴/32 = {J:.6g} mm⁴; τmáx = T·(d/2)/J = {tau:.4g} MPa."]
    elif sec.tipo == "circular_hueca":
        J = math.pi * (sec.d_ext_mm ** 4 - sec.d_int_mm ** 4) / 32
        tau = abs(T) * sec.d_ext_mm / 2 / J
        pasos = [f"J = π(D⁴ − d⁴)/32 = {J:.6g} mm⁴; τmáx = T·(D/2)/J = {tau:.4g} MPa (fibra exterior); "
                 f"en la interior {tau * sec.d_int_mm / sec.d_ext_mm:.4g} MPa."]
    elif sec.tipo == "cerrada_pared_delgada":
        Am = sec.area_encerrada_mm2
        per = sum(t.longitud_mm for t in sec.tramos)
        r_eq = 2 * Am / per
        tmax = max(t.espesor_mm for t in sec.tramos)
        if tmax / r_eq > 0.1:
            expl = (f"t/r = {tmax / r_eq:.3g} > 0,1 (r equivalente 2Am/perímetro = {r_eq:.4g} mm): la fórmula de "
                    "Bredt supone pared delgada.")
            return ValorTorsion(abstencion=AbstencionResistencia(regla="no_es_pared_delgada", motivo=expl,
                                                      que_hacer="Use la teoría de sección maciza o un análisis por "
                                                                "elementos finitos."), pasos=[expl])
        q = T / (2 * Am)
        J = 4 * Am ** 2 / sum(t.longitud_mm / t.espesor_mm for t in sec.tramos)
        tramos = [TramoTorsionSalida(tramo=i, tau_mpa=abs(q) / t.espesor_mm) for i, t in enumerate(sec.tramos)]
        tau = max(x.tau_mpa for x in tramos)
        pasos = [f"Flujo de cortante (Bredt): q = T/(2Am) = {q:.4g} N/mm, constante en el contorno.",
                 f"J = 4Am²/Σ(L/t) = {J:.6g} mm⁴; τ = q/t, máximo {tau:.4g} MPa donde la pared es más delgada."]
    else:
        for t in sec.tramos:
            if t.longitud_mm / t.espesor_mm < 10:
                expl = (f"Un tramo tiene L/t = {t.longitud_mm / t.espesor_mm:.3g} < 10: la fórmula J = ΣLt³/3 de "
                        "pared delgada abierta no aplica sin corrección.")
                return ValorTorsion(abstencion=AbstencionResistencia(regla="no_es_pared_delgada", motivo=expl,
                                                          que_hacer="Use el coeficiente de St. Venant para "
                                                                    "rectángulos gruesos."), pasos=[expl])
        J = sum(t.longitud_mm * t.espesor_mm ** 3 / 3 for t in sec.tramos)
        tramos = [TramoTorsionSalida(tramo=i, tau_mpa=abs(T) * t.espesor_mm / J) for i, t in enumerate(sec.tramos)]
        tau = max(x.tau_mpa for x in tramos)
        pasos = [f"Pared abierta: J = ΣLt³/3 = {J:.6g} mm⁴; τ = T·t/J, máximo {tau:.4g} MPa en la pared más gruesa."]
    phi = T * L / (s.g_mpa * J)
    rig = s.g_mpa * J / L / 1e6
    pasos.append(f"Giro φ = T·L/(G·J) = {phi:.6g} rad = {math.degrees(phi):.4g}°; rigidez GJ/L = {rig:.4g} kN·m/rad.")
    if s.tau_fluencia_mpa is not None and tau > s.tau_fluencia_mpa:
        expl = f"τmáx = {tau:.4g} MPa supera τy = {s.tau_fluencia_mpa:g} MPa: la teoría elástica no aplica."
        return ValorTorsion(abstencion=AbstencionResistencia(regla="fuera_rango_elastico", motivo=expl,
                                                  que_hacer="Aumente la sección o use torsión plástica."),
                            pasos=pasos + [expl])
    return ValorTorsion(j_mm4=J, tau_max_mpa=tau, angulo_giro_rad=phi, angulo_giro_grados=math.degrees(phi),
                        rigidez_torsional_knm_rad=rig, flujo_cortante_n_mm=q, tramos=tramos, pasos=pasos)
