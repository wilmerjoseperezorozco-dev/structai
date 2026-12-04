"""Resistencia a compresión axial de columnas por familia de material según la NSR-10 (#490 F0).

Cada función devuelve ResultadoColumna con la capacidad de la norma y la carga de Euler como cota elástica explícita.
Solo compresión axial centrada y pandeo por flexión alrededor del eje débil, con el mismo K·L en ambos ejes.
La capacidad que se entrega es siempre la de la norma; nada aquí la aumenta.
"""
from __future__ import annotations

import math
from typing import Literal

from .esquemas import ResultadoColumna
from .secciones import Propiedades

ES_MPA = 200_000.0
PHI_ACERO = 0.90          # F.2.5.1
PHI_CFST = 0.75           # F.2.9.2.1.2 (aplicado a perfil relleno por F.2.9.2.2.2)
KL_R_PREFERIDO = 200.0    # F.2.5.2
LAMBDA_MAX_MADERA = 50.0  # G.4.3.4 (75 solo durante la construcción)
LAMBDA_MAX_GUADUA = 150.0  # G.12.9.2.6
C_MADERA = {"aserrada": 0.80, "rolliza": 0.85, "laminada": 0.90}  # Tabla G.4.3-3

SUP_GENERAL = "Compresión axial centrada; pandeo por flexión con el mismo K·L en ambos ejes (gobierna el eje débil)."


def _positivo(nombre: str, v: float) -> None:
    if not (isinstance(v, (int, float)) and math.isfinite(v) and v > 0):
        raise ValueError(f"{nombre} debe ser un número positivo finito, llegó {v!r}")


def euler_kN(ei_nmm2: float, k: float, l_mm: float) -> float:
    """Pcr = π²EI/(KL)², en kN."""
    _positivo("EI", ei_nmm2), _positivo("K", k), _positivo("L", l_mm)
    return math.pi ** 2 * ei_nmm2 / (k * l_mm) ** 2 / 1e3


def fcr_flexion_acero(fy: float, klr: float) -> tuple[float, str]:
    """F.2.5.3-2 / F.2.5.3-3: esfuerzo crítico de pandeo por flexión.

    La norma da dos criterios casi equivalentes para la frontera (KL/r ≤ 4,71√(E/Fy) o Fe ≥ 0,44Fy; el primero equivale a
    Fe ≥ 0,445Fy). Se usa el de KL/r, el primero que cita.
    """
    fe = math.pi ** 2 * ES_MPA / klr ** 2                       # F.2.5.3-4
    if klr <= 4.71 * math.sqrt(ES_MPA / fy):
        return 0.658 ** (fy / fe) * fy, "inelastico"
    return 0.877 * fe, "elastico"


# ---------------------------------------------------------------- acero laminado (F.2.5.3)

def _limites_no_esbelto(forma: str, fy: float, esbeltez_placa: dict[str, float]) -> list[str]:
    """Tabla F.2.2.4-1a: relación ancho-espesor límite λr (no esbelto/esbelto) para compresión axial."""
    s = math.sqrt(ES_MPA / fy)
    lim = {"perfil_i": {"aleta": 0.56 * s, "alma": 1.49 * s},
           "tubo_rectangular": {"pared": 1.40 * s},
           "tubo_circular": {"D/t": 0.11 * ES_MPA / fy}}[forma]
    return [f"{k} = {esbeltez_placa[k]:.1f} > {v:.1f}" for k, v in lim.items() if esbeltez_placa[k] > v]


def acero_laminado(sec: Propiedades, forma: Literal["perfil_i", "tubo_rectangular", "tubo_circular"],
                   esbeltez_placa: dict[str, float], fy: float, k: float, l_mm: float) -> ResultadoColumna:
    """φcPn de un miembro de acero laminado o tubular sin elementos esbeltos (F.2.5.3).

    esbeltez_placa: perfil_i → {"aleta": bf/(2tf), "alma": h/tw}; tubo_rectangular → {"pared": b/t con b = ancho
    plano}; tubo_circular → {"D/t": D/t}.
    """
    for n, v in (("fy", fy), ("K", k), ("L", l_mm)):
        _positivo(n, v)
    esbeltos = _limites_no_esbelto(forma, fy, esbeltez_placa)
    if esbeltos:
        raise ValueError("sección con elementos esbeltos (Tabla F.2.2.4-1a: " + "; ".join(esbeltos)
                         + "); F.2.5.7 no está implementado")
    klr = k * l_mm / sec.r_min
    fcr, regimen = fcr_flexion_acero(fy, klr)
    pn = fcr * sec.area / 1e3                                    # F.2.5.3-1
    pcr = euler_kN(ES_MPA * sec.i_min, k, l_mm)
    sup = [SUP_GENERAL, f"Es = {ES_MPA:.0f} MPa."]
    if forma == "perfil_i":
        sup.append("Perfil I de simetría doble: no se verifica pandeo torsional (F.2.5.4); controla si la longitud no "
                   "arriostrada a torsión supera la de flexión.")
    if klr > KL_R_PREFERIDO:
        sup.append(f"KL/r = {klr:.0f} supera el valor preferido de {KL_R_PREFERIDO:.0f} (F.2.5.2).")
    return ResultadoColumna(familia="acero_laminado", base="LRFD", capacidad_kN=PHI_ACERO * pn, nominal_kN=pn,
                            phi=PHI_ACERO, pcr_euler_kN=pcr, fraccion_euler=pn / pcr, esbeltez=klr,
                            esbeltez_maxima=KL_R_PREFERIDO, regimen=regimen, clase_seccion=None,
                            area_mm2=sec.area, i_min_mm4=sec.i_min,
                            numerales=["F.2.5.1", "F.2.5.2", "F.2.5.3", "F.2.2.4"], supuestos=sup)


# ---------------------------------------------------------------- CFST: perfil tubular relleno (F.2.9.2.2)

def ec_concreto(fc: float, wc: float) -> float:
    """Ec = 0,043·wc^1,5·√f'c (F.2.9.2.1.2), con 1500 ≤ wc ≤ 2500 kg/m³."""
    if not 1500 <= wc <= 2500:
        raise ValueError("wc debe estar entre 1500 y 2500 kg/m³ (F.2.9.2.1.2)")
    return 0.043 * wc ** 1.5 * math.sqrt(fc)


def cfst(forma: Literal["tubo_rectangular", "tubo_circular"], acero: Propiedades, relleno: Propiedades,
         relacion_placa: float, fy: float, fc: float, wc: float, k: float, l_mm: float) -> ResultadoColumna:
    """φcPn de un perfil tubular relleno de concreto, sin barras longitudinales (F.2.9.2.2).

    relacion_placa: b/t (ancho plano) en tubo rectangular, D/t en circular. relleno: propiedades del núcleo.
    """
    for n, v in (("fy", fy), ("f'c", fc), ("K", k), ("L", l_mm), ("b/t o D/t", relacion_placa)):
        _positivo(n, v)
    if fc < 21 or fc > 70:
        raise ValueError("f'c fuera del rango de F.2.9.1.3 para concreto de peso normal (21 a 70 MPa)")
    if fy > 525:
        raise ValueError("Fy no puede tomarse mayor que 525 MPa en columnas compuestas (F.2.9.1.3)")
    if acero.area < 0.01 * (acero.area + relleno.area):
        raise ValueError("el acero debe ser al menos el 1 % del área compuesta (F.2.9.2.2.1)")
    ec = ec_concreto(fc, wc)
    lam = relacion_placa
    if forma == "tubo_rectangular":
        s = math.sqrt(ES_MPA / fy)
        lp, lr, lmax, c2 = 2.26 * s, 3.0 * s, 5.0 * s, 0.85            # Tabla F.2.9.1-1a; C2 (F.2.9.2-9b)
        fcr_local = 9 * ES_MPA / lam ** 2                               # F.2.9.2-10
    else:
        lp, lr, lmax, c2 = 0.15 * ES_MPA / fy, 0.19 * ES_MPA / fy, 0.31 * ES_MPA / fy, 0.95
        fcr_local = 0.72 * fy / (lam * fy / ES_MPA) ** 0.2              # F.2.9.2-11
    if lam > lmax:
        raise ValueError(f"relación ancho-espesor {lam:.1f} supera el máximo permitido {lmax:.1f} (Tabla F.2.9.1-1a)")
    as_, ac = acero.area, relleno.area
    pp = as_ * fy + c2 * fc * ac                                       # F.2.9.2-9b (sin barras: Asr = 0)
    if lam <= lp:
        clase, pno = "compacta", pp                                     # F.2.9.2-9a
    elif lam <= lr:
        py = as_ * fy + 0.7 * fc * ac                                   # F.2.9.2-9d
        clase, pno = "no_compacta", pp - (pp - py) / (lr - lp) ** 2 * (lam - lp) ** 2   # F.2.9.2-9c
    else:
        clase, pno = "esbelta", as_ * fcr_local + 0.7 * fc * ac          # F.2.9.2-9e
    c3 = min(0.6 + 2 * as_ / (ac + as_), 0.9)                          # F.2.9.2-13
    ei_eff = ES_MPA * acero.i_min + c3 * ec * relleno.i_min             # F.2.9.2-12
    pe = math.pi ** 2 * ei_eff / (k * l_mm) ** 2                         # F.2.9.2-5
    if pe >= 0.44 * pno:
        regimen, pn = "inelastico", pno * 0.658 ** (pno / pe)             # F.2.9.2-2
    else:
        regimen, pn = "elastico", 0.877 * pe                              # F.2.9.2-3
    pn_kN = pn / 1e3
    sup = [SUP_GENERAL, "Sin barras longitudinales dentro del tubo (Asr = 0).",
           f"Ec = 0,043·wc^1,5·√f'c = {ec:.0f} MPa con wc = {wc:.0f} kg/m³; C3 = {c3:.3f}.",
           "No se verifica la transferencia de carga acero-concreto (F.2.9.6) ni la flexocompresión.",
           "No se usa el mínimo opcional del tubo sin rellenar (F.2.9.2.2.2): la capacidad es la del miembro compuesto."]
    return ResultadoColumna(familia="cfst", base="LRFD", capacidad_kN=PHI_CFST * pn_kN, nominal_kN=pn_kN, phi=PHI_CFST,
                            pcr_euler_kN=pe / 1e3, fraccion_euler=pn / pe, esbeltez=k * l_mm * math.sqrt(
                                (as_ + ac) / (acero.i_min + relleno.i_min)),
                            esbeltez_maxima=KL_R_PREFERIDO, regimen=regimen, clase_seccion=clase,
                            area_mm2=as_ + ac, i_min_mm4=acero.i_min + relleno.i_min,
                            numerales=["F.2.9.2.2", "F.2.9.2.1.2", "F.2.9.1.3", "F.2.9.1.4"], supuestos=sup)


# ---------------------------------------------------------------- madera (G.4.3)

def madera(sec: Propiedades, tipo: Literal["aserrada", "rolliza", "laminada"], fc_estrella: float, e_min_mod: float,
           k: float, l_mm: float) -> ResultadoColumna:
    """Carga admisible Pa = Cp·Fc*·A de una columna maciza de madera (G.4.3.4 a G.4.3.6).

    fc_estrella: esfuerzo admisible a compresión paralela modificado por todos los factores excepto Cp, MPa.
    e_min_mod: módulo de elasticidad mínimo modificado E'min, MPa.
    """
    for n, v in (("Fc*", fc_estrella), ("E'min", e_min_mod), ("K", k), ("L", l_mm)):
        _positivo(n, v)
    le = k * l_mm
    lam = le / (sec.r_min * math.sqrt(12))                              # G.4.3-2
    if lam > LAMBDA_MAX_MADERA:
        raise ValueError(f"esbeltez λ = {lam:.1f} > {LAMBDA_MAX_MADERA:.0f} (G.4.3.4)")
    fce = 0.822 * e_min_mod / lam ** 2                                  # Tabla G.4.3-3 (= π²E'min/(ℓe/r)²)
    c = C_MADERA[tipo]
    a = (1 + fce / fc_estrella) / (2 * c)
    cp = a - math.sqrt(a ** 2 - fce / fc_estrella / c)                  # G.4.3-3
    pa = cp * fc_estrella * sec.area / 1e3                              # G.4.3-5
    pcr = euler_kN(e_min_mod * sec.i_min, k, l_mm)
    return ResultadoColumna(familia="madera", base="ASD", capacidad_kN=pa, pcr_euler_kN=pcr, fraccion_euler=pa / pcr,
                            esbeltez=lam, esbeltez_maxima=LAMBDA_MAX_MADERA,
                            regimen="elastico" if fce < fc_estrella else "inelastico",
                            area_mm2=sec.area, i_min_mm4=sec.i_min,
                            numerales=["G.4.3.4", "G.4.3.5", "G.4.3.6"],
                            supuestos=[SUP_GENERAL, f"Cp = {cp:.3f} con c = {c}.",
                                       "Sección sin perforaciones (área neta = área bruta).",
                                       "Fc* y E'min ya incluyen los factores de modificación del ingeniero."])


# ---------------------------------------------------------------- guadua rolliza (G.12.9.2)

def ck_guadua(e05: float, fc_mod: float) -> float:
    """Ck = 2,565·√(E0,05/F'c) (G.12.9-6)."""
    return 2.565 * math.sqrt(e05 / fc_mod)


def guadua(sec: Propiedades, n_culmos: int, fc_mod: float, e05: float, k: float, l_mm: float) -> ResultadoColumna:
    """Carga admisible de una columna de uno o varios culmos de guadua (G.12.9.2).

    fc_mod: esfuerzo admisible a compresión paralela modificado F'c, MPa. e05: módulo de elasticidad percentil 5, MPa.
    """
    for n, v in (("F'c", fc_mod), ("E0,05", e05), ("K", k), ("L", l_mm)):
        _positivo(n, v)
    lam = k * l_mm / sec.r_min                                          # G.12.9-3
    if lam > LAMBDA_MAX_GUADUA:
        raise ValueError(f"esbeltez λ = {lam:.1f} > {LAMBDA_MAX_GUADUA:.0f} (G.12.9.2.6)")
    ck = ck_guadua(e05, fc_mod)
    if lam < 30:
        regimen, f = "corta", fc_mod                                    # G.12.9-7
    elif lam < ck:
        regimen, f = "intermedia", fc_mod * (1 - 0.4 * (lam / ck) ** 3)  # G.12.9-8
    else:
        regimen, f = "larga", 3.3 * e05 / lam ** 2                      # G.12.9-9
    na = f * sec.area / 1e3
    pcr = euler_kN(e05 * sec.i_min, k, l_mm)
    sup = [SUP_GENERAL, f"Ck = {ck:.1f}; λ = {lam:.1f} ({regimen}).",
           "Área neta = área bruta del culmo (sin perforaciones).",
           "F'c y E0,05 ya incluyen los factores de modificación del ingeniero."]
    if n_culmos > 1:
        sup.append("Varios culmos: la inercia la fija el ingeniero según G.12.9.2.5 (suma simple salvo trabajo en conjunto garantizado).")
    if 30 <= ck:
        sup.append("En λ = Ck la norma pasa de la fórmula intermedia (0,60·F'c) a la larga (≈0,50·F'c): "
                   "la capacidad tiene un salto en ese punto; se aplica tal cual (G.12.9-8 y G.12.9-9).")
    return ResultadoColumna(familia="guadua", base="ASD", capacidad_kN=na, pcr_euler_kN=pcr, fraccion_euler=na / pcr,
                            esbeltez=lam, esbeltez_maxima=LAMBDA_MAX_GUADUA, regimen=regimen,
                            area_mm2=sec.area, i_min_mm4=sec.i_min,
                            numerales=["G.12.9.2.2", "G.12.9.2.6", "G.12.9.2.7"], supuestos=sup)
