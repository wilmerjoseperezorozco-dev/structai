"""Torsión (#1239): ejes circulares macizos y huecos, pared delgada cerrada (Bredt) y abierta.

Circular: τ = T·r/J, J = π(D⁴ − d⁴)/32. Cerrada: q = T/(2Am), τ = q/t, J = 4Am²/Σ(L/t).
Abierta: J = Σ L·t³/3, τ = T·t/J. Giro φ = T·L/(G·J).
"""
from __future__ import annotations

import math

from . import torsion_rectangular
from .schemas import AbstencionResistencia, SolicitudTorsion, TramoTorsionSalida, ValorTorsion


def resolver(s: SolicitudTorsion) -> ValorTorsion:
    sec, T = s.seccion, s.t_knm * 1e6                       # N·mm
    L = s.longitud_m * 1e3
    q = None
    tramos = None
    extra: dict = {}
    if sec.tipo == "circular_maciza":
        J = math.pi * sec.d_mm ** 4 / 32
        tau = abs(T) * sec.d_mm / 2 / J
        pasos = [f"J = πd⁴/32 = {J:.6g} mm⁴; τmáx = T·(d/2)/J = {tau:.4g} MPa."]
    elif sec.tipo == "circular_hueca":
        J = math.pi * (sec.d_ext_mm ** 4 - sec.d_int_mm ** 4) / 32
        tau = abs(T) * sec.d_ext_mm / 2 / J
        pasos = [f"J = π(D⁴ − d⁴)/32 = {J:.6g} mm⁴; τmáx = T·(D/2)/J = {tau:.4g} MPa (fibra exterior); "
                 f"en la interior {tau * sec.d_int_mm / sec.d_ext_mm:.4g} MPa."]
    elif sec.tipo == "rectangular_maciza":
        b, t = max(sec.b_mm, sec.h_mm), min(sec.b_mm, sec.h_mm)
        beta, alfa, k = torsion_rectangular.coeficientes(b, t)
        J = beta * b * t ** 3
        tau = abs(T) / (alfa * b * t ** 2)
        xc, yc = (sec.b_mm / 2, 0.0) if sec.b_mm >= sec.h_mm else (0.0, sec.h_mm / 2)   # centro del lado corto
        corto = math.hypot(*torsion_rectangular.esfuerzos_en(xc, yc, sec.b_mm, sec.h_mm, abs(T)))
        extra = dict(alfa_st_venant=alfa, beta_st_venant=beta, tau_lado_corto_mpa=corto)
        pasos = [f"Rectángulo {b:g} × {t:g} mm (b/t = {b / t:.4g}): la sección alabea y τ no es proporcional a la "
                 "distancia al centro; se usa la solución exacta en serie de St. Venant.",
                 f"β = {beta:.4f}, α = {alfa:.4f} → J = β·b·t³ = {J:.6g} mm⁴; τmáx = T/(α·b·t²) = {tau:.4g} MPa en el "
                 f"centro del lado largo; en el centro del lado corto {corto:.4g} MPa; en las esquinas 0."]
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
    area = {"circular_maciza": lambda: math.pi * sec.d_mm ** 2 / 4,
            "circular_hueca": lambda: math.pi * (sec.d_ext_mm ** 2 - sec.d_int_mm ** 2) / 4,
            "rectangular_maciza": lambda: sec.b_mm * sec.h_mm}.get(
        sec.tipo, lambda: sum(t.longitud_mm * t.espesor_mm for t in sec.tramos))()
    efic = J / area ** 2 * 2 * math.pi
    masa = s.densidad_kg_m3 * area * 1e-6 if s.densidad_kg_m3 else None
    pasos.append(f"Material: A = {area:.6g} mm²{f', masa {masa:.4g} kg/m' if masa else ''}; J/A² frente al círculo "
                 f"macizo de igual área = {efic:.4g} (tubo > 1 > cuadrado 0,88 > platina).")
    extra.update(area_mm2=area, eficiencia_relativa_circulo=efic, masa_kg_m=masa)
    phi = T * L / (s.g_mpa * J)
    rig = s.g_mpa * J / L / 1e6
    pasos.append(f"Giro φ = T·L/(G·J) = {phi:.6g} rad = {math.degrees(phi):.4g}°; rigidez GJ/L = {rig:.4g} kN·m/rad.")
    if s.tau_fluencia_mpa is not None and tau > s.tau_fluencia_mpa:
        expl = f"τmáx = {tau:.4g} MPa supera τy = {s.tau_fluencia_mpa:g} MPa: la teoría elástica no aplica."
        return ValorTorsion(abstencion=AbstencionResistencia(regla="fuera_rango_elastico", motivo=expl,
                                                  que_hacer="Aumente la sección o use torsión plástica."),
                            pasos=pasos + [expl])
    return ValorTorsion(**extra, j_mm4=J, tau_max_mpa=tau, angulo_giro_rad=phi, angulo_giro_grados=math.degrees(phi),
                        rigidez_torsional_knm_rad=rig, flujo_cortante_n_mm=q, tramos=tramos, pasos=pasos)
