"""Fricción seca de Coulomb (#1238 F3): bloque que desliza o vuelca, y banda sobre tambor (Euler-Eytelwein).

Bloque de base b y altura h sobre un plano a θ, empujado hacia arriba de la pendiente por P paralela al plano a una
altura a. Deslizamiento inminente: P = W(sen θ + μ cos θ). Vuelco inminente sobre la arista de arriba:
P·a = W(cos θ·b/2 + sen θ·h/2). Gana la menor. Sin P, baja solo si tan θ > μ y vuelca solo si tan θ > b/h.
"""
from __future__ import annotations

import math

from .schemas_f3 import FriccionBanda, FriccionBloque, ValorFriccion


def bloque(s: FriccionBloque) -> ValorFriccion:
    W, b, h, a, mu = s.peso_kn, s.base_m, s.altura_m, s.altura_fuerza_m, s.mu_estatico
    t = math.radians(s.angulo_plano_grados)
    N = W * math.cos(t)
    p_d = W * (math.sin(t) + mu * math.cos(t))
    p_v = W * (b * math.cos(t) + h * math.sin(t)) / (2 * a)
    rel = abs(p_d - p_v) / max(p_d, p_v)
    falla = "simultanea" if rel < 1e-9 else ("desliza" if p_d < p_v else "vuelca")
    p_min = max(0.0, W * (math.sin(t) - mu * math.cos(t)))
    pasos = [f"N = W·cos θ = {N:.4g} kN; fricción máxima μ·N = {mu * N:.4g} kN.",
             f"Deslizar hacia arriba: P = W(sen θ + μ cos θ) = {p_d:.4g} kN.",
             f"Volcar sobre la arista de arriba: P·a = W(cos θ·b/2 + sen θ·h/2) → P = {p_v:.4g} kN.",
             f"Gobierna {'el deslizamiento' if falla == 'desliza' else 'el vuelco' if falla == 'vuelca' else 'ambos a la vez'}"
             f" con P = {min(p_d, p_v):.4g} kN."]
    if p_min > 0:
        pasos.append(f"Sin P el bloque baja (tan θ = {math.tan(t):.4g} > μ = {mu:g}); para sostenerlo hace falta "
                     f"P ≥ W(sen θ − μ cos θ) = {p_min:.4g} kN.")
    return ValorFriccion(modo="bloque", p_deslizamiento_kn=p_d, p_vuelco_kn=p_v, p_critica_kn=min(p_d, p_v), falla=falla,
                         normal_kn=N, p_minima_para_sostener_kn=p_min, se_desliza_sin_fuerza=bool(math.tan(t) > mu),
                         se_vuelca_sin_fuerza=bool(math.tan(t) > b / h), pasos=pasos)


def banda(s: FriccionBanda) -> ValorFriccion:
    beta = math.radians(s.angulo_contacto_grados)
    expo = s.mu_estatico * beta
    if expo > 50:
        raise ValueError(f"μ·β = {expo:.3g}: la razón de tensiones e^(μβ) sale del rango físico (más de 50 en el exponente)")
    r = math.exp(expo)
    return ValorFriccion(modo="banda", tension_tensa_kn=s.tension_floja_kn * r, razon_tensiones=r,
                         pasos=[f"β = {s.angulo_contacto_grados:g}° = {beta:.6g} rad; T2/T1 = e^(μβ) = e^({expo:.6g}) = {r:.6g}.",
                                f"T2 = {s.tension_floja_kn:g}·{r:.6g} = {s.tension_floja_kn * r:.6g} kN (deslizamiento inminente)."])


def resolver(s) -> ValorFriccion:
    return bloque(s) if s.modo == "bloque" else banda(s)
