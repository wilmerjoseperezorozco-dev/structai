"""Pandeo de columnas (#1239) enlazado con motor-deformacion (column_theory: Euler y parábola de Johnson).

K por cuatro criterios (ver longitud_efectiva.py). Con material_columna:
- acero: Fcr, Pn = Fcr·Ag y φc·Pn por pandeo por flexión (F.2.5.3), que incluye esfuerzos residuales y falta de
  rectitud. Es la resistencia de diseño completa solo si la Tabla F.2.5.1-1 no exige otro estado límite (tubulares sin
  elementos esbeltos); si no, se devuelve como «solo pandeo por flexión», con los estados límite pendientes y sin
  veredicto (#1259). El veredicto Pu ≤ φcPn exige además que p_kn se declare mayorada;
- concreto: solo el tamiz de C.10.10.1 (se pueden o no ignorar los efectos de esbeltez) y K ≥ 1,0 en pórtico
  desplazable (C.10.10.7.2). No se calculan Euler/Johnson, factor de seguridad ni magnificación genéricos, que no son
  el procedimiento de C.10.10.6/C.10.10.7 (#1260).
Esbeltez preferible KL/r ≤ 200 en miembros de acero a compresión (F.2.5.2).
"""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

from .longitud_efectiva import CASOS, k_nomograma
from .schemas import AbstencionResistencia
from .schemas_f3 import EsbeltezConcretoC1010, PuntoCurvaColumna, ResistenciaAceroF253, SolicitudPandeo, ValorPandeo

_ruta = Path(__file__).resolve().parents[2] / "motor-deformacion" / "src" / "column_theory.py"
_spec = importlib.util.spec_from_file_location("motor_deformacion_column_theory", _ruta)
column_theory = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = column_theory
_spec.loader.exec_module(column_theory)

ESBELTEZ_LIMITE = 200.0
PHI_C = 0.90                      # NSR-10 F.2.5.1


# Tabla F.2.5.1-1: estados límite distintos del pandeo por flexión (F.2.5.3) que exige cada sección sin elementos esbeltos
_OTROS_SIN_ESBELTOS = {
    "tubular_rectangular": [], "tubular_circular": [],
    "i_doble_simetria": ["PT: pandeo por torsión (F.2.5.4)"],
    "i_simetria_simple": ["PFT: pandeo por flexo-torsión (F.2.5.4)"],
    "canal": ["PFT: pandeo por flexo-torsión (F.2.5.4)"],
    "t": ["PFT: pandeo por flexo-torsión (F.2.5.4)"],
    "angulo_doble": ["PFT: pandeo por flexo-torsión (F.2.5.4)", "miembro armado (F.2.5.6)"],
    "angulo_sencillo": ["ángulo sencillo a compresión (F.2.5.5, reemplaza a F.2.5.3)"],
    "otra": ["PT/PFT según la sección (F.2.5.4, Tabla F.2.5.1-1)"],
}


def estados_pendientes(seccion, esbeltos) -> list[str]:
    """Estados límite de la Tabla F.2.5.1-1 que F.2.5.3 no cubre para esta sección."""
    pend = list(_OTROS_SIN_ESBELTOS["otra" if seccion is None else seccion])
    if seccion is None:
        pend[0] = "PT/PFT: no se declaró seccion_acero (Tabla F.2.5.1-1)"
    if esbeltos is None:
        pend.append("PL: no se declaró si la sección tiene elementos esbeltos (Tabla F.2.4.1a)")
    elif esbeltos:
        pend.append("PL: pandeo local de elementos esbeltos (F.2.5.7)")
    return pend


def fcr_f253(e: float, fy: float, esbeltez: float) -> tuple[float, float, str]:
    """(Fe, Fcr, ecuación) de NSR-10 F.2.5.3."""
    fe = math.pi ** 2 * e / esbeltez ** 2 if esbeltez > 0 else math.inf
    if esbeltez <= 4.71 * math.sqrt(e / fy):
        return fe, (0.658 ** (fy / fe)) * fy if fe != math.inf else fy, "F.2.5.3-2"
    return fe, 0.877 * fe, "F.2.5.3-3"


def _k(s: SolicitudPandeo, pasos: list[str]):
    kt = kr = ka = None
    desp = s.desplazable
    if s.apoyos is not None:
        kt, kr, d = CASOS[s.apoyos]
        desp = d if desp is None else desp
        pasos.append(f"Caso {s.apoyos.replace('_', '-')}: K teórico {kt:g}, K recomendado {kr:g} (Comentario AISC 360, "
                     f"Tabla C-A-7.1); {'con' if d else 'sin'} desplazamiento lateral.")
    if s.criterio_k == "teorico":
        k = kt
    elif s.criterio_k == "recomendado":
        k = kr
    elif s.criterio_k == "nsr10_arriostrado":
        k, desp = 1.0, False
        pasos.append("K = 1,0: NSR-10 F.2.3.2 y F.2.21.2.3(a) (acero) y C.10.10.6.3 (concreto) en pórticos arriostrados.")
    else:
        k, ka = k_nomograma(s.g_a, s.g_b, s.desplazable)
        pasos.append(f"Nomograma {'desplazable' if s.desplazable else 'arriostrado'} con G_A = {s.g_a:g}, G_B = {s.g_b:g}: "
                     f"K = {k:.4f} (ecuación exacta); aproximación de Dumonteil {ka:.4f}.")
    return k, kt, kr, ka, desp


def resolver(s: SolicitudPandeo) -> ValorPandeo:
    pasos: list[str] = []
    k, kt, kr, ka, desp = _k(s, pasos)
    k_a_1 = False
    if s.material_columna == "concreto" and desp and k < 1.0:
        k, k_a_1 = 1.0, True
        pasos.append("C.10.10.7.2: en concreto con desplazamiento lateral K no puede ser menor de 1,0 → K = 1,0.")
    L = s.longitud_m * 1e3
    if s.material_columna == "concreto":
        return _concreto(s, k, kt, kr, ka, desp, k_a_1, L, pasos)
    P = (s.p_kn or 0.0) * 1e3
    res = column_theory.analizar_columna(P_aplicada=P, E=s.e_mpa, I=s.inercia_mm4, A=s.area_mm2, fy=s.fy_mpa, K=k, L=L)
    r = math.sqrt(s.inercia_mm4 / s.area_mm2)
    pcr_kn = res.carga_critica / 1e3
    euler = column_theory.carga_critica_euler(s.e_mpa, s.inercia_mm4, k, L) / 1e3
    pasos += [f"K = {k:.4g}, r = √(I/A) = {r:.4g} mm, KL/r = {res.esbeltez:.4g}; λc = π√(2E/fy) = "
              f"{res.esbeltez_transicion:.4g}.",
              (f"KL/r > λc: pandeo elástico (Euler) σcr = π²E/(KL/r)² = {res.esfuerzo_critico:.4g} MPa."
               if res.regimen == "euler" else
               f"KL/r ≤ λc: pandeo inelástico (Johnson) σcr = fy[1 − fy(KL/r)²/(4π²E)] = {res.esfuerzo_critico:.4g} "
               f"MPa (Euler daría {euler:.4g} kN)."),
              f"Carga crítica teórica Pcr = σcr·A = {pcr_kn:.4g} kN (columna perfecta, sin factor de resistencia)."]
    excede = res.esbeltez > ESBELTEZ_LIMITE
    if excede:
        pasos.append(f"KL/r = {res.esbeltez:.4g} > 200: NSR-10 F.2.5.2 recomienda no pasar de 200 en miembros a compresión.")
    acero = curva = conc = None
    if s.material_columna == "acero":
        fe, fcr, ec = fcr_f253(s.e_mpa, s.fy_mpa, res.esbeltez)
        pn = fcr * s.area_mm2 / 1e3
        pend = estados_pendientes(s.seccion_acero, s.elementos_esbeltos)
        completo = not pend
        if s.p_kn is None:
            motivo = None
        elif not completo:
            motivo = ("φcPn de F.2.5.3 es solo el pandeo por flexión; F.2.5.1 exige el menor de todos los estados límite "
                      "aplicables y faltan: " + "; ".join(pend) + ".")
        elif s.momento_knm:                      # #1239: con flexión, Pu ≤ φcPn no decide si la columna cumple
            motivo = ("hay momento: la columna es viga-columna y exige la ecuación de interacción de F.2.8.1 con los momentos de "
                      "segundo orden, que este motor no calcula. Pu y φcPn se entregan solo como el término axial.")
        elif not s.p_es_mayorada:
            motivo = "p_kn no se declaró mayorada (p_es_mayorada = false): Pu ≤ φcPn exige la carga de diseño."
        else:
            motivo = None
        acero = ResistenciaAceroF253(fe_mpa=fe, limite_esbeltez=4.71 * math.sqrt(s.e_mpa / s.fy_mpa), ecuacion=ec,
                                     fcr_mpa=fcr, pn_kn=pn, phi_c=PHI_C, phi_pn_kn=PHI_C * pn,
                                     alcance="resistencia_de_diseno" if completo else "solo_pandeo_por_flexion",
                                     estados_limite_sin_verificar=pend,
                                     cumple=None if (s.p_kn is None or motivo) else s.p_kn <= PHI_C * pn,
                                     motivo_sin_veredicto=motivo)
        curva = []
        for lam in [0.0] + [10.0 * i for i in range(1, 21)]:
            f = s.fy_mpa if lam == 0 else fcr_f253(s.e_mpa, s.fy_mpa, lam)[1]
            curva.append(PuntoCurvaColumna(esbeltez=lam, fcr_mpa=f, phi_fcr_mpa=PHI_C * f))
        pasos.append(f"Acero NSR-10 F.2.5.3: Fe = {fe:.4g} MPa; KL/r {'≤' if ec == 'F.2.5.3-2' else '>'} 4,71√(E/Fy) = "
                     f"{acero.limite_esbeltez:.4g} → {ec}: Fcr = {fcr:.4g} MPa; Pn = {pn:.4g} kN (nominal), "
                     f"φcPn = {PHI_C * pn:.4g} kN (diseño, φc = 0,90).")
        pasos.append("Tabla F.2.5.1-1: " + ("F.2.5.3 es el único estado límite aplicable a esta sección; φcPn es la "
                                            "resistencia de diseño." if completo else
                                            "faltan " + "; ".join(pend) + ". φcPn queda como pandeo por flexión, sin "
                                            "veredicto."))
        if motivo and s.p_kn is not None:
            pasos.append("Sin veredicto: " + motivo)
    base = dict(k=k, criterio_k=s.criterio_k, desplazable=desp, k_teorico=kt, k_recomendado=kr,
                k_aproximado_dumonteil=ka, radio_giro_mm=r, esbeltez=res.esbeltez,
                esbeltez_transicion=res.esbeltez_transicion, excede_esbeltez_200=excede, regimen=res.regimen,
                esfuerzo_critico_mpa=res.esfuerzo_critico, carga_critica_kn=pcr_kn, resistencia_acero=acero,
                esbeltez_concreto=conc, curva_columna=curva)
    if s.p_kn is None:
        return ValorPandeo(**base, pasos=pasos)
    if P >= res.carga_critica:
        expl = f"P = {s.p_kn:g} kN ≥ Pcr = {pcr_kn:.4g} kN: la columna pandea."
        return ValorPandeo(**base, abstencion=AbstencionResistencia(
            regla="pandeo", motivo=expl, que_hacer="Aumente la inercia, arriostre o acorte la longitud no arriostrada."),
            pasos=pasos + [expl])
    fa = res.factor_amplificacion
    # #1335: con P = 0 no hay demanda que dividir: el factor de seguridad no existe (no es infinito ni un número grande)
    fs = res.factor_seguridad if math.isfinite(res.factor_seguridad) else None
    pasos.append("P ≈ 0: sin demanda de compresión no hay factor de seguridad; la amplificación de segundo orden es 1."
                 if fs is None else
                 f"FS = Pcr/P = {fs:.4g}; amplificación de segundo orden 1/(1 − P/Pcr) = {fa:.4g}.")
    sv = None
    if s.momento_knm is not None:
        sv, _ = column_theory.esfuerzo_combinado_viga_columna(P, s.area_mm2, s.momento_knm * 1e6, s.modulo_s_mm3,
                                                              res.carga_critica)
        pasos.append(f"Viga-columna: σ = P/A + M·amplificación/S = {sv:.4g} MPa.")
    return ValorPandeo(**base, factor_seguridad=fs, factor_amplificacion=fa,
                       sigma_viga_columna_mpa=sv, pasos=pasos)


def _concreto(s: SolicitudPandeo, k, kt, kr, ka, desp, k_a_1, L, pasos) -> ValorPandeo:
    """Solo el tamiz de C.10.10.1: kℓu/r contra 22 (desplazable, C.10-6) o 34 − 12·M1/M2 ≤ 40 (arriostrado, C.10-7)."""
    r = math.sqrt(s.inercia_mm4 / s.area_mm2)
    lam = k * L / r
    if desp:
        lim, m = 22.0, None
    else:
        m = 1.0 if s.m1_m2 is None else s.m1_m2
        lim = min(34 - 12 * m, 40.0)
    conc = EsbeltezConcretoC1010(limite=lim, m1_m2_usado=m, puede_ignorar_esbeltez=lam <= lim, k_llevado_a_1=k_a_1)
    pasos += [f"K = {k:.4g}, r = √(I/A) = {r:.4g} mm, kℓu/r = {lam:.4g}.",
              f"Concreto C.10.10.1: kℓu/r = {lam:.4g} {'≤' if conc.puede_ignorar_esbeltez else '>'} {lim:.4g} → "
              f"{'se pueden ignorar' if conc.puede_ignorar_esbeltez else 'hay que considerar'} los efectos de esbeltez "
              "(C.10.10.2: análisis de segundo orden o magnificación de momentos C.10.10.6/C.10.10.7 con cargas "
              "mayoradas, no implementados aquí)."]
    return ValorPandeo(k=k, criterio_k=s.criterio_k, desplazable=desp, k_teorico=kt, k_recomendado=kr,
                       k_aproximado_dumonteil=ka, radio_giro_mm=r, esbeltez=lam, excede_esbeltez_200=lam > ESBELTEZ_LIMITE,
                       esbeltez_concreto=conc, pasos=pasos)
