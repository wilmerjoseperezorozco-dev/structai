"""Carga combinada en un punto (#1239 F3): axial + flexión biaxial + torsión + cortante → estado de esfuerzo y falla.

σz = N/A − Mx·y/Ix − My·x/Iy. Torsión (solo circular): τ = T·ρ/J en dirección tangente (−y, x)/ρ.
Cortante: τ = V·Q/(I·b) promedio sobre la cuerda que pasa por el punto (Jourawski).
"""
from __future__ import annotations

import math

from . import esfuerzos
from .schemas import SolicitudEsfuerzos
from .schemas_f3 import SolicitudCombinada, ValorCombinada


def _circ(R, r, u):
    """Q y ancho de la cuerda a la coordenada u (respecto al eje neutro) en un círculo hueco de radios R > r ≥ 0."""
    a = max(R * R - u * u, 0.0)
    c = max(r * r - u * u, 0.0)
    return (2 / 3) * (a ** 1.5 - c ** 1.5), 2 * (math.sqrt(a) - math.sqrt(c))


def resolver(s: SolicitudCombinada) -> ValorCombinada:
    sec, x, y = s.seccion, s.x_mm, s.y_mm
    N, Mx, My, T, Vx, Vy = s.n_kn * 1e3, s.mx_knm * 1e6, s.my_knm * 1e6, s.t_knm * 1e6, s.vx_kn * 1e3, s.vy_kn * 1e3
    if sec.tipo == "rectangular_maciza":
        b, h = sec.b_mm, sec.h_mm
        if abs(x) > b / 2 * (1 + 1e-12) or abs(y) > h / 2 * (1 + 1e-12):
            raise ValueError("El punto queda fuera de la sección")
        if T != 0:
            raise ValueError("Torsión en sección rectangular maciza no implementada: use sección circular o "
                             "POST /resistencia/torsion con pared delgada")
        A, Ix, Iy = b * h, b * h ** 3 / 12, h * b ** 3 / 12
        ty = Vy * (b * (h / 2 - abs(y)) * (h / 2 + abs(y)) / 2) / (Ix * b)
        tx = Vx * (h * (b / 2 - abs(x)) * (b / 2 + abs(x)) / 2) / (Iy * h)
        tt = 0.0
        tor_x = tor_y = 0.0
        geo = f"rectángulo {b:g} × {h:g} mm"
    else:
        R = (sec.d_mm if sec.tipo == "circular_maciza" else sec.d_ext_mm) / 2
        r = 0.0 if sec.tipo == "circular_maciza" else sec.d_int_mm / 2
        rho = math.hypot(x, y)
        if rho > R * (1 + 1e-12) or rho < r * (1 - 1e-12):
            raise ValueError("El punto queda fuera de la sección")
        A, I = math.pi * (R ** 2 - r ** 2), math.pi * (R ** 4 - r ** 4) / 4
        Ix = Iy = I
        J = 2 * I
        tt = T * rho / J
        tor_x, tor_y = (-tt * y / rho, tt * x / rho) if rho > 0 else (0.0, 0.0)
        qy, by = _circ(R, r, y)
        qx, bx = _circ(R, r, x)
        ty = Vy * qy / (I * by) if by > 0 else 0.0
        tx = Vx * qx / (I * bx) if bx > 0 else 0.0
        geo = f"círculo R = {R:g}{f', hueco r = {r:g}' if r else ''} mm"
    sa = N / A
    sf = -Mx * y / Ix - My * x / Iy
    sz = sa + sf
    tzx, tzy = tor_x + tx, tor_y + ty
    est = esfuerzos.resolver(SolicitudEsfuerzos(sigma_x_mpa=sz, sigma_y_mpa=0.0, tau_xy_mpa=tzx, sigma_z_mpa=0.0,
                                                tau_xz_mpa=tzy, tau_yz_mpa=0.0, material=s.material))
    pasos = [f"Sección: {geo}; A = {A:.6g} mm², Ix = {Ix:.6g}, Iy = {Iy:.6g} mm⁴; punto ({x:g}, {y:g}) mm.",
             f"σz = N/A − Mx·y/Ix − My·x/Iy = {sa:.4g} + {sf:.4g} = {sz:.4g} MPa.",
             f"Torsión τ = Tρ/J = {tt:.4g} MPa (componentes {tor_x:.4g}, {tor_y:.4g}); cortante VQ/(Ib): "
             f"τx = {tx:.4g}, τy = {ty:.4g} MPa.",
             f"En el punto: σz = {sz:.4g}, τzx = {tzx:.4g}, τzy = {tzy:.4g} MPa."] + est.pasos
    return ValorCombinada(sigma_z_mpa=sz, tau_zx_mpa=tzx, tau_zy_mpa=tzy, sigma_axial_mpa=sa, sigma_flexion_mpa=sf,
                          tau_torsion_mpa=tt, tau_cortante_x_mpa=tx, tau_cortante_y_mpa=ty, estado=est, pasos=pasos)
