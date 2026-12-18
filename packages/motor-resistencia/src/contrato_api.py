"""Salida con contrato uniforme de motor-resistencia (#1239)."""
from __future__ import annotations

from . import axial, esfuerzos, flexion, material, recipientes, torsion
from .schemas import (ResultadoAxial, ResultadoEsfuerzos, ResultadoFlexionSeccion, ResultadoMaterial, ResultadoRecipiente,
                      ResultadoTorsion, SolicitudAxial, SolicitudEsfuerzos, SolicitudFlexionSeccion, SolicitudMaterial,
                      SolicitudRecipiente, SolicitudTorsion)

_REF = ("Resistencia de materiales (mecánica de sólidos elástica lineal), segundo eslabón de la secuencia de mecánica "
        "(épica #1237): esfuerzo y deformación, torsión, flexión y cortante, transformación de esfuerzos, criterios de falla")
_UN = "fuerzas en kN, momentos en kN·m, dimensiones de sección en mm, esfuerzos en MPa"


def _adv(v):
    return [f"Abstención ({v.abstencion.regla}): {v.abstencion.motivo}"] if getattr(v, "abstencion", None) else []


def axial_contrato(s: SolicitudAxial) -> ResultadoAxial:
    v = axial.resolver(s)
    adv = _adv(v)
    if not any(t.fy_mpa for t in s.tramos):
        adv.append("Sin fy declarado no se verifica que los esfuerzos queden en el rango elástico.")
    if any(x.esfuerzo_mpa < 0 for x in v.tramos or []):
        adv.append("Hay tramos en compresión: no se verifica el pandeo (POST /deformacion para Euler/Johnson).")
    return ResultadoAxial(valor=v, unidad_si=_UN + ", longitudes de barra en m, desplazamientos en mm",
                          ecuacion="σ = N/A; δ = N·L/(E·A) + α·ΔT·L; compatibilidad Σδ = holgura",
                          referencia_normativa=_REF,
                          supuestos=["Elástico lineal, prismático por tramos, carga axial centrada.",
                                     "Muros rígidos; la holgura se cierra solo si la barra se alarga."],
                          en_borde_dominio=False, advertencias=adv)


def torsion_contrato(s: SolicitudTorsion) -> ResultadoTorsion:
    v = torsion.resolver(s)
    sup = ["Elástico lineal, sección constante, torsión uniforme (sin alabeo restringido)."]
    if s.seccion.tipo == "abierta_pared_delgada":
        sup.append("Las secciones abiertas son muy flexibles en torsión: si el alabeo está restringido en los apoyos "
                   "aparecen esfuerzos normales que este cálculo no incluye.")
    return ResultadoTorsion(valor=v, unidad_si=_UN + ", longitud del eje en m, giro en rad",
                            ecuacion={"circular_maciza": "τ = T·r/J, J = πd⁴/32; φ = TL/(GJ)",
                                      "circular_hueca": "τ = T·r/J, J = π(D⁴ − d⁴)/32; φ = TL/(GJ)",
                                      "cerrada_pared_delgada": "q = T/(2Am); τ = q/t; J = 4Am²/Σ(L/t) (Bredt)",
                                      "abierta_pared_delgada": "J = ΣLt³/3; τ = T·t/J"}[s.seccion.tipo],
                            referencia_normativa=_REF, supuestos=sup, en_borde_dominio=False, advertencias=_adv(v))


def flexion_contrato(s: SolicitudFlexionSeccion) -> ResultadoFlexionSeccion:
    v = flexion.resolver(s)
    adv = []
    if v.cortante is None and s.vy_kn != 0:
        adv.append("Sección asimétrica (Ixy ≠ 0): no se entrega τ = VQ/(Ib); el cortante en secciones abiertas "
                   "asimétricas depende del centro de corte.")
    if any(r.e_mpa for r in s.rectangulos):
        adv.append("Sección transformada con adherencia perfecta entre materiales; para concreto agrietado declare "
                   "solo la zona en compresión.")
    return ResultadoFlexionSeccion(valor=v, unidad_si=_UN,
                            ecuacion="σ = n·(N/A + a·X + b·Y) con [Ixy Ix; Iy Ixy]·[a; b] = [−Mx; −My]; τ = VQ/(Ib); q = VQ/I",
                            referencia_normativa=_REF,
                            supuestos=["Navier-Bernoulli: las secciones planas siguen planas; elástico lineal.",
                                       "Rectángulos sin traslapes; los huecos quedan dentro de partes sólidas."],
                            en_borde_dominio=False, advertencias=adv)


def esfuerzos_contrato(s: SolicitudEsfuerzos) -> ResultadoEsfuerzos:
    v = esfuerzos.resolver(s)
    adv = []
    if s.material is None:
        adv.append("Sin material declarado no se evalúa ningún criterio de falla.")
    return ResultadoEsfuerzos(valor=v, unidad_si="esfuerzos en MPa, ángulos en grados",
                              ecuacion="σx' = C + D·cos2θ + τ·sen2θ; σ1,2 = C ± R; Tresca σ1 − σ3; "
                                       "von Mises √(½Σ(σi − σj)²); Rankine; Coulomb-Mohr σ1/ft − σ3/fc = 1/FS",
                              referencia_normativa=_REF,
                              supuestos=["El criterio lo fija el tipo de material: dúctil → Tresca y von Mises; frágil → "
                                         "Rankine y Coulomb-Mohr.", "Material isótropo."],
                              en_borde_dominio=False, advertencias=adv)


def recipiente_contrato(s: SolicitudRecipiente) -> ResultadoRecipiente:
    v = recipientes.resolver(s)
    return ResultadoRecipiente(valor=v, unidad_si="presión y esfuerzos en MPa, dimensiones en mm",
                               ecuacion="cilindro: σθ = pr/t, σL = pr/(2t); esfera: σ = pr/(2t)",
                               referencia_normativa=_REF,
                               supuestos=["Pared delgada (t/r ≤ 0,1), presión interna uniforme, lejos de tapas y "
                                          "uniones."],
                               en_borde_dominio=bool(v.relacion_t_r > 0.08 and not v.abstencion), advertencias=_adv(v) +
                               ["No verifica eficiencia de juntas soldadas ni los códigos de recipientes a presión."])


def material_contrato(s: SolicitudMaterial) -> ResultadoMaterial:
    v = material.resolver(s)
    adv = ["La curva es un dato de ensayo que declara quien llama; el motor no la corrige por área real (curva de "
           "ingeniería)."]
    return ResultadoMaterial(valor=v, unidad_si="esfuerzos y módulos en MPa; energía por volumen en MJ/m³",
                             ecuacion="fy por desfase de 0,2 %; μ = εrot·E/fy; resiliencia fy²/(2E); tenacidad ∫σ dε",
                             referencia_normativa=_REF,
                             supuestos=["Clasificación dúctil si εrotura ≥ 5 % (criterio de texto, no normativo)."],
                             en_borde_dominio=False, advertencias=adv)
