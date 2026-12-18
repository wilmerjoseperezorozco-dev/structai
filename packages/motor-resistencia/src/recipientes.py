"""Recipientes de pared delgada (#1239): cilíndrico σθ = pr/t, σL = pr/2t; esférico σ = pr/2t. Solo si t/r ≤ 0,1."""
from __future__ import annotations

import math

from .schemas import AbstencionResistencia, SolicitudRecipiente, ValorRecipiente


def resolver(s: SolicitudRecipiente) -> ValorRecipiente:
    p, r, t = s.presion_mpa, s.radio_interior_mm, s.espesor_mm
    rel = t / r
    if rel > 0.1:
        expl = f"t/r = {rel:.3g} > 0,1: la pared no es delgada y σ = pr/t subestima el esfuerzo en la cara interior."
        return ValorRecipiente(abstencion=AbstencionResistencia(regla="pared_gruesa", motivo=expl,
                                                     que_hacer="Use las ecuaciones de Lamé para cilindros de pared gruesa."),
                               relacion_t_r=rel, pasos=[expl])
    if s.forma == "cilindrico":
        st, sl = p * r / t, p * r / (2 * t)
        vm = math.sqrt(st ** 2 - st * sl + sl ** 2)
        pasos = [f"σθ = pr/t = {p:g}·{r:g}/{t:g} = {st:.4g} MPa; σL = pr/(2t) = {sl:.4g} MPa."]
    else:
        st = sl = p * r / (2 * t)
        vm = st
        pasos = [f"σ = pr/(2t) = {st:.4g} MPa en cualquier dirección tangente."]
    tau = st / 2
    pasos.append(f"Cara exterior (σr = 0): τmáx absoluto = σmáx/2 = {tau:.4g} MPa; von Mises = {vm:.4g} MPa. En la "
                 f"cara interior σr = −p, τmáx = (σmáx + p)/2 = {(st + p) / 2:.4g} MPa.")
    fs = s.fy_mpa / vm if s.fy_mpa else None
    if fs is not None:
        pasos.append(f"FS (von Mises) = fy/σvm = {fs:.4g}.")
    return ValorRecipiente(relacion_t_r=rel, sigma_circunferencial_mpa=st, sigma_longitudinal_mpa=sl,
                           tau_max_absoluto_mpa=tau, sigma_von_mises_mpa=vm, factor_seguridad_von_mises=fs, pasos=pasos)
