"""Resistencia a compresión axial de columnas por familia de material según la NSR-10 (#490 F0).

Cada función devuelve ResultadoColumna con la capacidad de la norma y la carga de Euler como cota elástica explícita.
Solo compresión axial centrada y pandeo por flexión alrededor del eje débil, con el mismo K·L en ambos ejes.
La capacidad que se entrega es siempre la de la norma; nada aquí la aumenta.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Literal, Optional

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor.entradas import es_magnitud  # noqa: E402

from .esquemas import ResultadoColumna
from .secciones import Propiedades

ES_MPA = 200_000.0
G_MPA = 77_200.0          # F.2.5.4 (NSR-10 pág. F-49): módulo de cortante del acero
PHI_ACERO = 0.90          # F.2.5.1
PHI_CFST = 0.75           # F.2.9.2.1.2 (aplicado a perfil relleno por F.2.9.2.2.2)
KL_R_PREFERIDO = 200.0    # F.2.5.2
LAMBDA_MAX_MADERA = 50.0  # G.4.3.4 (75 solo durante la construcción)
LAMBDA_MAX_GUADUA = 150.0  # G.12.9.2.6
C_MADERA = {"aserrada": 0.80, "rolliza": 0.85, "laminada": 0.90}  # Tabla G.4.3-3

SUP_GENERAL = "Compresión axial centrada; pandeo por flexión con el mismo K·L en ambos ejes (gobierna el eje débil)."


def _positivo(nombre: str, v: float) -> None:
    if not (es_magnitud(v) and v > 0):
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


def fcr_de_fe(fy: float, fe: float) -> tuple[float, str]:
    """F.2.5.3-2 / F.2.5.3-3 con el criterio en Fe (Fe ≥ 0,44Fy), que F.2.5.4(b) usa para el pandeo torsional."""
    if fe >= 0.44 * fy:
        return 0.658 ** (fy / fe) * fy, "inelastico"
    return 0.877 * fe, "elastico"


def fe_torsional_simetria_doble(sec: Propiedades, kz_lz_mm: float) -> float:
    """F.2.5.4-4 (NSR-10 pág. F-48): Fe = [π²·E·Cw/(Kz·Lz)² + G·J]·1/(Ix + Iy), en MPa."""
    if sec.j is None or sec.cw is None:
        raise ValueError("la sección no trae J y Cw: no se puede verificar el pandeo torsional (F.2.5.4)")
    return (math.pi ** 2 * ES_MPA * sec.cw / kz_lz_mm ** 2 + G_MPA * sec.j) / (sec.i_min + sec.i_max)


# ---------------------------------------------------------------- acero laminado (F.2.5.3)

def _limites_no_esbelto(forma: str, fy: float, esbeltez_placa: dict[str, float]) -> list[str]:
    """Tabla F.2.2.4-1a: relación ancho-espesor límite λr (no esbelto/esbelto) para compresión axial."""
    s = math.sqrt(ES_MPA / fy)
    lim = {"perfil_i": {"aleta": 0.56 * s, "alma": 1.49 * s},
           "tubo_rectangular": {"pared": 1.40 * s},
           "tubo_circular": {"D/t": 0.11 * ES_MPA / fy}}[forma]
    for k in lim:
        if k not in esbeltez_placa:
            raise ValueError(f"falta la relación ancho-espesor «{k}» de {forma}")
        _positivo(k, esbeltez_placa[k])                        # #490: D/t = −1 pasaba como sección compacta
    return [f"{k} = {esbeltez_placa[k]:.1f} > {v:.1f}" for k, v in lim.items() if esbeltez_placa[k] > v]


def acero_laminado(sec: Propiedades, forma: Literal["perfil_i", "tubo_rectangular", "tubo_circular"],
                   esbeltez_placa: dict[str, float], fy: float, k: float, l_mm: float, *,
                   kz_lz_mm: Optional[float] = None) -> ResultadoColumna:
    """φcPn de un miembro de acero laminado o tubular sin elementos esbeltos (F.2.5.3 y, en perfil I, F.2.5.4).

    esbeltez_placa: perfil_i → {"aleta": bf/(2tf), "alma": h/tw}; tubo_rectangular → {"pared": b/t con b = ancho
    plano}; tubo_circular → {"D/t": D/t}.
    kz_lz_mm: longitud efectiva a torsión Kz·Lz. Obligatoria en perfil I (#559 C-02): la Tabla F.2.5.1-1 (pág. F-46)
    pide para la I de simetría doble los estados límite de pandeo por flexión (F.2.5.3) y por torsión (F.2.5.4), y Pn es
    el menor (F.2.5.1). En tubos no aplica (Tabla F.2.5.1-1: solo pandeo por flexión).
    """
    for n, v in (("fy", fy), ("K", k), ("L", l_mm), ("área", sec.area), ("I mínima", sec.i_min)):
        _positivo(n, v)
    if forma == "perfil_i":
        if kz_lz_mm is None:
            raise ValueError("perfil I: falta Kz·Lz, la longitud efectiva a torsión del miembro, para el pandeo "
                             "torsional (F.2.5.4; Tabla F.2.5.1-1)")
        _positivo("Kz·Lz", kz_lz_mm)
    esbeltos = _limites_no_esbelto(forma, fy, esbeltez_placa)
    if esbeltos:
        raise ValueError("sección con elementos esbeltos (Tabla F.2.2.4-1a: " + "; ".join(esbeltos)
                         + "); F.2.5.7 no está implementado")
    klr = k * l_mm / sec.r_min
    fcr, regimen = fcr_flexion_acero(fy, klr)
    pn = fcr * sec.area / 1e3                                    # F.2.5.3-1
    pcr = euler_kN(ES_MPA * sec.i_min, k, l_mm)
    sup = [SUP_GENERAL, f"Es = {ES_MPA:.0f} MPa."]
    numerales = ["F.2.5.1", "F.2.5.2", "F.2.5.3", "F.2.2.4"]
    if forma == "perfil_i":
        fe_t = fe_torsional_simetria_doble(sec, kz_lz_mm)
        fcr_t, regimen_t = fcr_de_fe(fy, fe_t)
        pn_t = fcr_t * sec.area / 1e3                              # F.2.5.4-1
        gobierna = "torsión (F.2.5.4)" if pn_t < pn else "flexión (F.2.5.3)"
        sup.append(f"Pandeo torsional F.2.5.4-4 con Kz·Lz = {kz_lz_mm:.0f} mm, G = {G_MPA:.0f} MPa, "
                   f"J = {sec.j:.4g} mm⁴, Cw = {sec.cw:.4g} mm⁶: Fe = {fe_t:.1f} MPa, Pn = {pn_t:.1f} kN; "
                   f"por flexión Pn = {pn:.1f} kN. Gobierna {gobierna}.")
        numerales.append("F.2.5.4")
        if pn_t < pn:
            pn, regimen = pn_t, regimen_t
    if klr > KL_R_PREFERIDO:
        sup.append(f"KL/r = {klr:.0f} supera el valor preferido de {KL_R_PREFERIDO:.0f} (F.2.5.2).")
    return ResultadoColumna(familia="acero_laminado", base="LRFD", capacidad_kN=PHI_ACERO * pn, nominal_kN=pn,
                            phi=PHI_ACERO, pcr_euler_kN=pcr, fraccion_euler=pn / pcr, esbeltez=klr,
                            esbeltez_maxima=KL_R_PREFERIDO, regimen=regimen, clase_seccion=None,
                            area_mm2=sec.area, i_min_mm4=sec.i_min,
                            numerales=numerales, supuestos=sup)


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
# #559 S-03: constantes cotejadas con el PDF oficial de la NSR-10 (Título G, capítulo G.12), tabla y página exactas.
#   Tabla G.12.7-1 (pág. G-109): esfuerzos admisibles Fi, MPa, CH = 12 %.
#   Tabla G.12.7-2 (pág. G-109): módulos de elasticidad, MPa, CH = 12 %.
#   Tabla G.12.7-4 (pág. G-111): CD por duración de carga (columna de compresión paralela).
#   Tabla G.12.7-5 (pág. G-112): Cm por contenido de humedad (filas Fc y módulo de elasticidad).
#   Tabla G.12.7-6 (pág. G-112): Ct por temperatura (filas Fc y módulo de elasticidad).
#   G.12.6.7 (pág. G-109): no se usa guadua estructural por encima de 65 °C.
#   G.12.9-6 a G.12.9-9 (págs. G-121 a G-123): Ck, columnas cortas, intermedias y largas; λ ≤ 150 (G.12.9.2.6).
#   Tabla G.12.9-1 (pág. G-120): k = 1,0 (dos extremos articulados) o 2,1 (empotrado y libre).
ESFUERZOS_ADMISIBLES_GUADUA = {"Fb": 15.0, "Ft": 18.0, "Fc": 14.0, "Fp": 1.4, "Fv": 1.2}      # Tabla G.12.7-1
MODULOS_GUADUA = {"E0.5": 9_500.0, "E0.05": 7_500.0, "Emin": 4_000.0}                       # Tabla G.12.7-2
CD_GUADUA_COMPRESION = {"permanente": 0.90, "diez_anos": 1.00, "dos_meses": 1.15, "siete_dias": 1.25,
                        "diez_minutos": 1.60, "impacto": 2.00}                                   # Tabla G.12.7-4, Fc ∥
CM_GUADUA_FC = {12: 1.00, 13: 0.96, 14: 0.91, 15: 0.87, 16: 0.83, 17: 0.79, 18: 0.74, 19: 0.70}   # Tabla G.12.7-5
CM_GUADUA_E = {12: 1.00, 13: 0.99, 14: 0.97, 15: 0.96, 16: 0.94, 17: 0.93, 18: 0.91, 19: 0.90}    # Tabla G.12.7-5
CT_GUADUA_FC = {"humedo": (1.0, 0.65, 0.40), "seco": (1.0, 0.80, 0.60)}     # Tabla G.12.7-6: T ≤ 37; 37–52; 52–65 °C
CT_GUADUA_E = {"humedo": (1.0, 0.80, 0.80), "seco": (1.0, 0.90, 0.80)}      # Tabla G.12.7-6
T_MAX_GUADUA_C = 65.0                                                         # G.12.6.7
K_GUADUA = {"articulada_articulada": 1.0, "empotrada_libre": 2.1}             # Tabla G.12.9-1
LAMBDA_CORTA_GUADUA = 30.0                                                    # Tabla G.12.9-2 (pág. G-121)


def _cm_guadua(tabla: dict[int, float], ch_pct: float) -> float:
    """Tabla G.12.7-5 por columnas enteras de CH; un CH intermedio toma la columna siguiente (la menor, lado seguro)."""
    if ch_pct <= 12:
        return tabla[12]
    if ch_pct >= 19:
        return tabla[19]
    return tabla[math.ceil(ch_pct - 1e-9)]


def _ct_indice(temperatura_c: float) -> int:
    if temperatura_c > T_MAX_GUADUA_C:
        raise ValueError(f"T = {temperatura_c:g} °C > {T_MAX_GUADUA_C:g} °C: G.12.6.7 no permite guadua estructural")
    return 0 if temperatura_c <= 37 else (1 if temperatura_c <= 52 else 2)


def guadua_modificada(duracion: Literal["permanente", "diez_anos", "dos_meses", "siete_dias", "diez_minutos", "impacto"],
                      ch_pct: float = 12.0, temperatura_c: float = 20.0,
                      condicion: Literal["seco", "humedo"] = "seco") -> dict[str, float]:
    """F'c y E'0,05 de la guadua con G.12.7-3: Fi' = Fi·CD·Cm·Ct (CL, CF, Cr y Cc no aplican a una columna a compresión
    axial; Cp tampoco, porque G.12.9.2.7 ya trae la estabilidad en sus tres fórmulas). El módulo no lleva CD: la Tabla
    G.12.7-4 modifica solo esfuerzos. Devuelve los factores para trazarlos."""
    if duracion not in CD_GUADUA_COMPRESION:
        raise ValueError(f"duración '{duracion}' no válida: {tuple(CD_GUADUA_COMPRESION)}")
    for n, v in (("CH", ch_pct), ("T", temperatura_c)):
        if not (es_magnitud(v)):
            raise ValueError(f"{n} debe ser un número finito, llegó {v!r}")
    if ch_pct < 0:
        raise ValueError("CH no puede ser negativo")
    if condicion not in CT_GUADUA_FC:
        raise ValueError("condición de servicio: 'seco' o 'humedo' (Tabla G.12.7-6)")
    i = _ct_indice(temperatura_c)
    cd = CD_GUADUA_COMPRESION[duracion]
    cm_fc, cm_e = _cm_guadua(CM_GUADUA_FC, ch_pct), _cm_guadua(CM_GUADUA_E, ch_pct)
    ct_fc, ct_e = CT_GUADUA_FC[condicion][i], CT_GUADUA_E[condicion][i]
    return {"fc_mod": ESFUERZOS_ADMISIBLES_GUADUA["Fc"] * cd * cm_fc * ct_fc,
            "e05_mod": MODULOS_GUADUA["E0.05"] * cm_e * ct_e,
            "CD": cd, "Cm_Fc": cm_fc, "Cm_E": cm_e, "Ct_Fc": ct_fc, "Ct_E": ct_e}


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
    if lam < LAMBDA_CORTA_GUADUA:
        regimen, f = "corta", fc_mod                                    # G.12.9-7 (pág. G-122)
    elif lam < ck:
        regimen, f = "intermedia", fc_mod * (1 - 0.4 * (lam / ck) ** 3)  # G.12.9-8 (pág. G-122): 1 − (2/5)(λ/Ck)³
    else:
        regimen, f = "larga", min(3.3 * e05 / lam ** 2, fc_mod)         # G.12.9-9 (pág. G-123): fc ≤ F'c
    na = f * sec.area / 1e3
    pcr = euler_kN(e05 * sec.i_min, k, l_mm)
    sup = [SUP_GENERAL, f"Ck = {ck:.1f}; λ = {lam:.1f} ({regimen}).",
           "Área neta = área bruta del culmo (sin perforaciones).",
           "F'c y E0,05 ya incluyen los factores de modificación del ingeniero."]
    if n_culmos > 1:
        sup.append("Varios culmos: la inercia la fija el ingeniero según G.12.9.2.5 (suma simple salvo trabajo en conjunto garantizado).")
    if LAMBDA_CORTA_GUADUA <= ck:
        salto_30 = 0.4 * (LAMBDA_CORTA_GUADUA / ck) ** 3
        sup.append(f"La norma tiene dos saltos propios (#559 S-03, cotejados con G.12.9-7 a G.12.9-9, págs. G-122 y "
                   f"G-123): en λ = 30 pasa de F'c a F'c·(1 − 0,4·(30/Ck)³), una caída de {100 * salto_30:.1f} %, y en "
                   "λ = Ck de 0,60·F'c a 3,3·E0,05/Ck² (≈0,50·F'c). Las fronteras exactas usan el tramo siguiente "
                   "(la norma da desigualdades estrictas): del lado seguro.")
    return ResultadoColumna(familia="guadua", base="ASD", capacidad_kN=na, pcr_euler_kN=pcr, fraccion_euler=na / pcr,
                            esbeltez=lam, esbeltez_maxima=LAMBDA_MAX_GUADUA, regimen=regimen,
                            area_mm2=sec.area, i_min_mm4=sec.i_min,
                            numerales=["G.12.9.2.2", "G.12.9.2.6", "G.12.9.2.7"], supuestos=sup)
