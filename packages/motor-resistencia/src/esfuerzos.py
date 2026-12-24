"""Estados de esfuerzo (#1239): transformación en el plano, círculo de Mohr, principales 3D y criterios de falla.

El criterio lo decide el tipo de material, no quien llama: dúctil → Tresca y von Mises; frágil → Rankine y
Coulomb-Mohr. Convención: tracción positiva, τxy positivo en la cara x en la dirección +y.
"""
from __future__ import annotations

import math

import numpy as np

from .schemas import CriterioFalla, EstadoRotado, SolicitudEsfuerzos, ValorEsfuerzos


def _rotar(sx, sy, txy, th):
    c, s2 = math.cos(2 * th), math.sin(2 * th)
    m, d = (sx + sy) / 2, (sx - sy) / 2
    return m + d * c + txy * s2, m - d * c - txy * s2, -d * s2 + txy * c


def _fs(resistencia, demanda):
    return None if demanda <= 0 else resistencia / demanda


def resolver(s: SolicitudEsfuerzos) -> ValorEsfuerzos:
    sx, sy, txy = s.sigma_x_mpa, s.sigma_y_mpa, s.tau_xy_mpa
    plano = s.sigma_z_mpa is None and s.tau_xz_mpa is None and s.tau_yz_mpa is None
    sz, txz, tyz = (s.sigma_z_mpa or 0.0), (s.tau_xz_mpa or 0.0), (s.tau_yz_mpa or 0.0)
    c, R = (sx + sy) / 2, math.hypot((sx - sy) / 2, txy)
    thp = 0.5 * math.atan2(2 * txy, sx - sy)
    tensor = np.array([[sx, txy, txz], [txy, sy, tyz], [txz, tyz, sz]])
    pr = sorted(np.linalg.eigvalsh(tensor).tolist(), reverse=True)
    pr = [0.0 if abs(v) < 1e-12 * max(1.0, float(np.abs(tensor).max())) else v for v in pr]
    s1, s2, s3 = pr
    pasos = [f"Centro del círculo de Mohr C = (σx + σy)/2 = {c:.4g} MPa; radio R = √(((σx − σy)/2)² + τxy²) = {R:.4g} MPa.",
             f"Principales en el plano: σ = C ± R = {c + R:.4g} y {c - R:.4g} MPa a θp = {math.degrees(thp):.3f}°; "
             f"τmáx en el plano = R = {R:.4g} MPa.",
             f"Principales {'con σz = 0 ' if plano else ''}(autovalores del tensor): σ1 = {s1:.4g}, σ2 = {s2:.4g}, "
             f"σ3 = {s3:.4g} MPa; τmáx absoluto = (σ1 − σ3)/2 = {(s1 - s3) / 2:.4g} MPa."]
    if plano and (c + R) * (c - R) > 0:
        pasos.append("Los dos principales del plano tienen el mismo signo: el cortante máximo absoluto está fuera del "
                     "plano xy (usa el 0 de la dirección z).")
    rot = []
    for g in s.angulos_grados:
        a, b, t = _rotar(sx, sy, txy, math.radians(g))
        rot.append(EstadoRotado(angulo_grados=g, sigma_x_mpa=a, sigma_y_mpa=b, tau_xy_mpa=t))
    crit = None
    m = s.material
    if m is not None:
        if m.tipo == "ductil":
            tr = s1 - s3
            vm = math.sqrt(((s1 - s2) ** 2 + (s2 - s3) ** 2 + (s3 - s1) ** 2) / 2)
            crit = [CriterioFalla(criterio="tresca", esfuerzo_equivalente_mpa=tr, factor_seguridad=_fs(m.fy_mpa, tr),
                             cumple=tr <= m.fy_mpa),
                    CriterioFalla(criterio="von_mises", esfuerzo_equivalente_mpa=vm, factor_seguridad=_fs(m.fy_mpa, vm),
                             cumple=vm <= m.fy_mpa)]
            pasos.append(f"Material dúctil (fy = {m.fy_mpa:g} MPa): Tresca σ1 − σ3 = {tr:.4g}; von Mises = {vm:.4g} MPa.")
        else:
            ft, fc = m.ft_mpa, m.fc_mpa
            fs_r = [v for v in (_fs(ft, s1), _fs(fc, -s3)) if v is not None]
            fs_rank = min(fs_r) if fs_r else None
            if s1 >= 0 >= s3:
                d = s1 / ft - s3 / fc
                fs_cm = None if d <= 0 else 1 / d
            elif s3 > 0:
                fs_cm = _fs(ft, s1)
            else:
                fs_cm = _fs(fc, -s3)
            crit = [CriterioFalla(criterio="rankine", factor_seguridad=fs_rank, cumple=fs_rank is None or fs_rank >= 1),
                    CriterioFalla(criterio="coulomb_mohr", factor_seguridad=fs_cm, cumple=fs_cm is None or fs_cm >= 1)]
            pasos.append(f"Material frágil (ft = {ft:g}, fc = {fc:g} MPa): Rankine FS = "
                         f"{'—' if fs_rank is None else f'{fs_rank:.4g}'}; Coulomb-Mohr σ1/ft − σ3/fc = 1/FS → FS = "
                         f"{'—' if fs_cm is None else f'{fs_cm:.4g}'}.")
    return ValorEsfuerzos(estado_plano=plano, centro_mohr_mpa=c, radio_mohr_mpa=R, sigma_1_plano_mpa=c + R,
                          sigma_2_plano_mpa=c - R, angulo_principal_grados=math.degrees(thp), tau_max_plano_mpa=R,
                          principales_mpa=pr, tau_max_absoluto_mpa=(s1 - s3) / 2, rotados=rot, criterios=crit,
                          pasos=pasos)
