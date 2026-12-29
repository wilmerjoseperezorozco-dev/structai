"""Carga axial (#1239): barras escalonadas en serie, temperatura, hiperestáticas por compatibilidad y holgura.

Tramo i entre los nudos i e i+1; el nudo 0 está empotrado. δi = Ni·Li/(Ei·Ai) + αi·ΔTi·Li.
Empotrada-empotrada: la reacción derecha R sale de la compatibilidad Σδi = holgura (0 si no hay).
"""
from __future__ import annotations

from .schemas import AbstencionResistencia, SolicitudAxial, TramoAxialSalida, ValorAxial

TOL = 1e-9


def resolver(s: SolicitudAxial) -> ValorAxial:
    n = len(s.tramos)
    if any(c.nudo > n for c in s.cargas):
        raise ValueError(f"Hay cargas en nudos que no existen: los nudos van de 1 a {n}")
    if s.holgura_mm is not None and s.apoyos != "empotrado_empotrado":
        raise ValueError("La holgura solo aplica con apoyos empotrado_empotrado")
    # Normal en el tramo i por las cargas (extremo derecho libre): suma de las cargas en los nudos > i
    n0 = [sum(c.p_kn for c in s.cargas if c.nudo > i) for i in range(n)]
    flex = [t.longitud_m * 1e3 * 1e3 / (t.e_mpa * t.area_mm2) for t in s.tramos]          # mm por kN
    term = [(t.alfa_por_c or 0.0) * (t.delta_t_c or 0.0) * t.longitud_m * 1e3 for t in s.tramos]  # mm
    u_libre = sum(f * N + d for f, N, d in zip(flex, n0, term))
    pasos = [f"{n} tramo(s); flexibilidades L/(EA) = {', '.join(f'{f:.4g}' for f in flex)} mm/kN.",
             f"Con el extremo derecho libre: N = {', '.join(f'{x:.4g}' for x in n0)} kN y el extremo se mueve "
             f"{u_libre:.4g} mm (térmico {sum(term):.4g} mm)."]
    contacto = None
    r = 0.0
    if s.apoyos == "empotrado_empotrado":
        g = s.holgura_mm or 0.0
        if s.holgura_mm is not None and u_libre <= g:
            contacto = False
            pasos.append(f"El extremo se mueve {u_libre:.4g} mm ≤ holgura {g:g} mm: no toca el muro, R = 0.")
        else:
            contacto = True
            r = (g - u_libre) / sum(flex)
            pasos.append(f"Compatibilidad: Σδ = {u_libre:.4g} + R·{sum(flex):.4g} = {g:g} mm → R = {r:.4g} kN "
                         f"({'compresión' if r < 0 else 'tracción'} añadida en toda la barra).")
    N = [x + r for x in n0]
    salida, u, desp = [], 0.0, [0.0]
    for i, (t, Ni, f, d) in enumerate(zip(s.tramos, N, flex, term)):
        sigma = Ni * 1e3 / t.area_mm2
        dl = Ni * f + d
        u += dl
        desp.append(u)
        salida.append(TramoAxialSalida(tramo=i, normal_kn=Ni, esfuerzo_mpa=sigma,
                                       deformacion_unitaria=dl / (t.longitud_m * 1e3), alargamiento_mm=dl,
                                       alargamiento_termico_mm=d))
        if t.fy_mpa is not None and abs(sigma) > t.fy_mpa:
            expl = f"En el tramo {i} |σ| = {abs(sigma):.4g} MPa supera fy = {t.fy_mpa:g} MPa: la teoría elástica no aplica."
            pasos.append(expl)
            return ValorAxial(hiperestatica=s.apoyos == "empotrado_empotrado", contacto_muro_derecho=contacto,
                              abstencion=AbstencionResistencia(regla="fuera_rango_elastico", motivo=expl,
                                                    que_hacer="Aumente el área o use un análisis inelástico "
                                                              "(redistribución plástica)."), pasos=pasos)
    r_izq = -(sum(c.p_kn for c in s.cargas) + r)
    res_eq = r_izq + sum(c.p_kn for c in s.cargas) + r
    objetivo = (s.holgura_mm or 0.0) if contacto else desp[-1]
    res_comp = desp[-1] - objetivo if s.apoyos == "empotrado_empotrado" else 0.0
    escala = max([abs(c.p_kn) for c in s.cargas] + [abs(r), 1.0])
    if abs(res_eq) > TOL * escala or abs(res_comp) > 1e-6 * max(abs(u_libre), 1e-3):
        raise ValueError("Abstención: equilibrio o compatibilidad no cierran")
    pasos += [f"Tramo {x.tramo}: N = {x.normal_kn:.4g} kN, σ = {x.esfuerzo_mpa:.4g} MPa, δ = {x.alargamiento_mm:.4g} mm"
              for x in salida]
    pasos.append(f"Chequeo: R_izq + ΣP + R_der = {res_eq:.2g} kN; desplazamiento final {desp[-1]:.6g} mm.")
    return ValorAxial(hiperestatica=s.apoyos == "empotrado_empotrado", contacto_muro_derecho=contacto, tramos=salida,
                      desplazamientos_nudos_mm=desp, reaccion_izquierda_kn=r_izq,
                      reaccion_derecha_kn=r if s.apoyos == "empotrado_empotrado" else None,
                      residuo_equilibrio_kn=res_eq, residuo_compatibilidad_mm=res_comp, pasos=pasos)
