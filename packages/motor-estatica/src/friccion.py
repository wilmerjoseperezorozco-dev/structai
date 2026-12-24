"""Fricción seca de Coulomb (#1238 F3): bloque que desliza o vuelca, y banda sobre tambor (Euler-Eytelwein).

Bloque de base b y altura h sobre un plano a θ, empujado hacia arriba de la pendiente por P paralela al plano a una
altura a. Deslizamiento inminente: P = W(sen θ + μ cos θ). Vuelco inminente sobre la arista de arriba:
P·a = W(cos θ·b/2 + sen θ·h/2). Gana la menor. Sin P, baja solo si tan θ > μ y vuelca solo si tan θ > b/h.
Cuña: bloque contra una pared vertical sobre una cuña de ángulo α que se empuja en horizontal; equilibrio de los dos
cuerpos con fricción inminente en las tres superficies, para subir y para bajar (autobloqueo).
"""
from __future__ import annotations

import math

import numpy as np

from .schemas_f3 import FriccionBanda, FriccionBloque, FriccionCuna, NormalesCuna, ValorFriccion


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


TOL_CUNA = 1e-9


def _cuna(s: FriccionCuna, sentido: int):
    """sentido = +1: la cuña entra y el bloque sube; −1: la cuña sale y el bloque baja (fricciones invertidas).
    Incógnitas N1 (pared), N2 (cuña–bloque), N3 (piso) y P (fuerza horizontal sobre la cuña, + hacia adentro)."""
    a = math.radians(s.angulo_cuna_grados)
    m1, m2, m3 = sentido * s.mu_pared, sentido * s.mu_cuna_bloque, sentido * s.mu_piso
    sx, cy = math.sin(a) + m2 * math.cos(a), math.cos(a) - m2 * math.sin(a)
    A = np.array([[-1.0, sx, 0, 0],            # bloque ΣFx
                  [-m1, cy, 0, 0],             # bloque ΣFy
                  [0, -sx, -m3, 1.0],          # cuña ΣFx
                  [0, -cy, 1.0, 0]])           # cuña ΣFy
    b = np.array([0.0, s.peso_bloque_kn, 0.0, s.peso_cuna_kn])
    if abs(cy - m1 * sx) <= 1e-12:
        raise ValueError("Abstención: la cuña se traba (cos α − μ2 sen α − μ1(sen α + μ2 cos α) = 0)")
    x = np.linalg.solve(A, b)
    n1, n2, n3, p = (float(v) for v in x)
    # Chequeo independiente: equilibrio del conjunto bloque + cuña (las fuerzas entre ellos se cancelan).
    rx = -n1 + p - m3 * n3
    ry = -m1 * n1 + n3 - s.peso_bloque_kn - s.peso_cuna_kn
    res = max(abs(rx), abs(ry)) / max(abs(p), n1, n3, s.peso_bloque_kn, 1e-12)
    return n1, n2, n3, p, res


def cuna(s: FriccionCuna) -> ValorFriccion:
    n1, n2, n3, p_sub, res_s = _cuna(s, +1)
    if min(n1, n2, n3) < 0:
        raise ValueError("Abstención: la cuña no puede levantar el bloque con esas fricciones (una normal sale "
                         f"negativa: N1 = {n1:.4g}, N2 = {n2:.4g}, N3 = {n3:.4g} kN); el conjunto se traba")
    n1b, n2b, n3b, p_baj, res_b = _cuna(s, -1)
    res = max(res_s, res_b)
    if res > TOL_CUNA:
        raise ValueError(f"Abstención: el equilibrio del conjunto no cierra (residuo {res:.2e})")
    auto = p_baj <= 0
    a = s.angulo_cuna_grados
    pasos = [f"Bloque (sube, fricciones hacia abajo y hacia la pared): ΣFx: N1 = N2(sen α + μ2 cos α); ΣFy: "
             f"N2(cos α − μ2 sen α) − μ1·N1 = W, con α = {a:g}°.",
             f"N2 = W/(cos α − μ2 sen α − μ1(sen α + μ2 cos α)) = {n2:.4g} kN; N1 = {n1:.4g} kN.",
             f"Cuña: ΣFy: N3 = N2(cos α − μ2 sen α) + Wc = {n3:.4g} kN; ΣFx: P = N2(sen α + μ2 cos α) + μ3·N3 = "
             f"{p_sub:.4g} kN.",
             f"Bajada inminente (fricciones invertidas): P = {p_baj:.4g} kN → "
             + ("hay que tirar de la cuña para sacarla: es autobloqueante." if auto else
                "el bloque expulsa la cuña si se suelta: no es autobloqueante."),
             f"Chequeo independiente: equilibrio del conjunto bloque + cuña (residuo {res:.1e})."]
    return ValorFriccion(modo="cuna", p_subir_kn=p_sub, p_bajar_kn=p_baj, autobloqueante=auto,
                         normales_subir=NormalesCuna(pared_kn=n1, cuna_bloque_kn=n2, piso_kn=n3),
                         residuo_equilibrio=res, pasos=pasos)


def resolver(s) -> ValorFriccion:
    return {"bloque": bloque, "banda": banda, "cuna": cuna}[s.modo](s)
