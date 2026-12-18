"""Salida con contrato uniforme de motor-estatica (#1238)."""
from __future__ import annotations

from . import armaduras, cuerpos
from .cuerpos import _u
from .schemas import ResultadoArmadura, ResultadoCuerpos, SolicitudArmadura, SolicitudCuerpos

_REF = ("Estática de cuerpos rígidos (equilibrio en el plano, ΣFx = ΣFy = ΣM = 0) y método de las secciones; "
        "curso de Estática, primer eslabón de la secuencia de mecánica (épica #1237)")


def cuerpos_contrato(s: SolicitudCuerpos) -> ResultadoCuerpos:
    valor, cond = cuerpos.resolver(s)
    adv = []
    if valor.abstencion:
        adv.append(f"Abstención ({valor.abstencion.regla}): {valor.abstencion.motivo}")
    for r in valor.reacciones or []:
        if r.tipo == "rodillo":
            ap = next(a for a in s.apoyos if a.id == r.apoyo)
            if (r.rx_kn, r.ry_kn) != (0.0, 0.0) and float(_u(ap.angulo_grados) @ [r.rx_kn, r.ry_kn]) < 0:
                adv.append(f"El rodillo {r.apoyo} tendría que tirar del cuerpo (reacción contraria a {ap.angulo_grados:g}°):"
                           " verifique que el apoyo real resiste levantamiento o cambie el apoyo.")
    return ResultadoCuerpos(
        valor=valor, unidad_si="fuerzas en kN, momentos en kN·m, longitudes en m",
        ecuacion="Por cuerpo: ΣFx = 0, ΣFy = 0, ΣM = 0; rótula: fuerzas iguales y opuestas sin momento; "
                 "secciones: N = −ΣF·t, V = ΣF·n, M = −ΣM_corte del tramo izquierdo",
        referencia_normativa=_REF,
        supuestos=["Cuerpos rígidos: la geometría no cambia con la carga (primer orden) y no importa el material.",
                   "Rótulas sin fricción; los rodillos y bielas transmiten fuerza solo en su dirección.",
                   "Cargas distribuidas lineales por tramo recto, por metro de longitud del tramo.",
                   "Momentos antihorarios positivos; N > 0 en tracción; M > 0 comprime la fibra del lado +n."],
        en_borde_dominio=bool(cond > cuerpos.COND_BORDE), advertencias=adv)


def armadura_contrato(s: SolicitudArmadura) -> ResultadoArmadura:
    valor, cond = armaduras.resolver(s)
    adv = [f"Abstención ({valor.abstencion.regla}): {valor.abstencion.motivo}"] if valor.abstencion else []
    if valor.barras_fuerza_nula:
        adv.append("Las barras de fuerza nula no sobran: estabilizan la armadura ante otras cargas y reducen la longitud "
                   "de pandeo de las barras comprimidas.")
    return ResultadoArmadura(
        valor=valor, unidad_si="fuerzas en kN, longitudes en m",
        ecuacion="Por nudo: ΣFx = 0, ΣFy = 0 con barras biarticuladas de fuerza axial (> 0 tracción)",
        referencia_normativa=_REF,
        supuestos=["Nudos articulados sin fricción y cargas solo en los nudos: cada barra trabaja solo a fuerza axial.",
                   "Peso propio de las barras incluido solo si se declara como carga en sus nudos.",
                   "No verifica resistencia ni pandeo de las barras: eso es diseño (acero, madera), no estática."],
        en_borde_dominio=bool(cond > cuerpos.COND_BORDE), advertencias=adv)
