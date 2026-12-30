"""Salida con contrato uniforme de motor-resistencia (#1239)."""
from __future__ import annotations

from . import axial, combinada, eje, esfuerzos, flexion, material, pandeo, recipientes, torsion
from .schemas import (ResultadoAxial, ResultadoEsfuerzos, ResultadoFlexionSeccion, ResultadoMaterial, ResultadoRecipiente,
                      ResultadoTorsion, SolicitudAxial, SolicitudEsfuerzos, SolicitudFlexionSeccion, SolicitudMaterial,
                      SolicitudRecipiente, SolicitudTorsion)
from .schemas_f3 import (ResultadoCombinada, ResultadoEje, ResultadoPandeo, SolicitudCombinada, SolicitudEje,
                         SolicitudPandeo)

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
    adv = _adv(v)
    if s.seccion.tipo == "rectangular_maciza":
        sup.append("Rectángulo: solución exacta en serie de St. Venant (Timoshenko y Goodier); la sección alabea.")
        adv.append("En un empotramiento el alabeo queda impedido: en secciones macizas solo cambia los esfuerzos cerca "
                   "del apoyo (principio de Saint-Venant, del orden de la dimensión mayor de la sección).")
    if s.seccion.tipo == "abierta_pared_delgada":
        sup.append("Las secciones abiertas son muy flexibles en torsión: si el alabeo está restringido en los apoyos "
                   "aparecen esfuerzos normales que este cálculo no incluye.")
    return ResultadoTorsion(valor=v, unidad_si=_UN + ", longitud del eje en m, giro en rad",
                            ecuacion={"circular_maciza": "τ = T·r/J, J = πd⁴/32; φ = TL/(GJ)",
                                      "circular_hueca": "τ = T·r/J, J = π(D⁴ − d⁴)/32; φ = TL/(GJ)",
                                      "cerrada_pared_delgada": "q = T/(2Am); τ = q/t; J = 4Am²/Σ(L/t) (Bredt)",
                                      "rectangular_maciza": "J = β·b·t³; τmáx = T/(α·b·t²) (St. Venant, serie exacta)",
                                      "abierta_pared_delgada": "J = ΣLt³/3; τ = T·t/J"}[s.seccion.tipo],
                            referencia_normativa=_REF, supuestos=sup, en_borde_dominio=False, advertencias=adv)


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
                                          "uniones. En el cilindro, σL supone extremos cerrados que pasan su empuje a la pared."],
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


def combinada_contrato(s: SolicitudCombinada) -> ResultadoCombinada:
    v = combinada.resolver(s)
    adv = []
    if s.material is None:
        adv.append("Sin material declarado no se evalúa ningún criterio de falla.")
    if s.vx_kn or s.vy_kn:
        adv.append("El cortante VQ/(Ib) es el promedio sobre la cuerda que pasa por el punto; en secciones "
                   "circulares el real varía a lo ancho de la cuerda.")
    return ResultadoCombinada(valor=v, unidad_si=_UN,
                              ecuacion="σz = N/A − Mx·y/Ix − My·x/Iy; τ = Tρ/J + VQ/(Ib); estado y criterio en el punto",
                              referencia_normativa=_REF,
                              supuestos=["Elástico lineal, superposición de efectos, sección prismática.",
                                         "Torsión: círculo sin alabeo; rectángulo por la serie de St. Venant."],
                              en_borde_dominio=False, advertencias=adv)


def pandeo_contrato(s: SolicitudPandeo) -> ResultadoPandeo:
    v = pandeo.resolver(s)
    adv = _adv(v)
    if v.excede_esbeltez_200:
        adv.append("KL/r > 200: NSR-10 F.2.5.2 recomienda no superarlo en miembros a compresión.")
    if s.criterio_k == "teorico":
        adv.append("K teórico de bordes ideales: en el diseño práctico los empotramientos no son perfectos y los "
                   "valores de diseño son mayores (ver k_recomendado). No reemplaza la NSR-10 (F.2.5 acero, C.10.10 "
                   "concreto).")
    if s.criterio_k == "recomendado":
        adv.append("K recomendado del Comentario de AISC 360 (Tabla C-A-7.1): no está en el texto de la NSR-10; úselo "
                   "como referencia de diseño, no como requisito normativo.")
    if s.criterio_k == "nomograma":
        adv.append("El nomograma supone que todas las columnas del piso pandean a la vez y vigas en curvatura doble "
                   "(arriostrado simple); corrija G si las vigas lejanas están articuladas o empotradas.")
    if s.material_columna == "generico":
        adv.append("Sin material de columna no se calcula la resistencia de diseño: Pcr es la carga crítica teórica de "
                   "una columna perfecta, no una resistencia (use material_columna = acero para F.2.5.3).")
    if s.material_columna == "concreto":
        adv.append("Concreto: solo el tamiz de esbeltez de C.10.10.1. Si no se pueden ignorar los efectos de esbeltez, el "
                   "diseño exige análisis de segundo orden o la magnificación de momentos de C.10.10.6/C.10.10.7 (EI "
                   "efectivo, Cm, 0,75Pc, momento mínimo, cargas mayoradas), que este motor no hace.")
    ra = v.resistencia_acero
    if ra is not None and ra.alcance == "solo_pandeo_por_flexion":
        adv.append("Acero: φcPn es solo el pandeo por flexión (F.2.5.3); F.2.5.1 exige el menor de los estados límite "
                   "aplicables y faltan: " + "; ".join(ra.estados_limite_sin_verificar) + ". No es la resistencia de "
                   "diseño de la sección.")
    if ra is not None and ra.motivo_sin_veredicto:
        adv.append("Sin veredicto de compresión: " + ra.motivo_sin_veredicto)
    return ResultadoPandeo(valor=v, unidad_si="fuerzas en kN, esfuerzos en MPa, dimensiones en mm, longitud en m",
                           ecuacion="Pcr = π²EI/(KL)²; Johnson σcr = fy[1 − fy(KL/r)²/(4π²E)] si KL/r ≤ π√(2E/fy)",
                           referencia_normativa=_REF + "; NSR-10 F.2.3.2, F.2.5.1–F.2.5.3, F.2.21.2.3, C.10.10.1, "
                                                       "C.10.10.6.3 y C.10.10.7.2; Comentario AISC 360 Tabla C-A-7.1 y "
                                                       "ecuaciones C-A-7-1/C-A-7-2 (nomograma)",
                           supuestos=["Columna recta, prismática, carga centrada, pandeo por flexión en el plano de la "
                                      "inercia dada.", "Teoría de columnas de motor-deformacion (Euler y Johnson)."],
                           en_borde_dominio=bool(v.esbeltez_transicion is not None and
                                                 abs(v.esbeltez - v.esbeltez_transicion) < 0.05 * v.esbeltez_transicion),
                           advertencias=adv)


def eje_contrato(s: SolicitudEje) -> ResultadoEje:
    v = eje.resolver(s)
    return ResultadoEje(valor=v, unidad_si="torsores en kN·m, esfuerzos en MPa, giros en rad",
                        ecuacion="φ = TL/(GJ); compatibilidad Σφ = 0 con dos empotramientos; τ = T·r/J",
                        referencia_normativa=_REF,
                        supuestos=["Ejes elásticos circulares o rectangulares macizos (St. Venant), tramos "
                                   "prismáticos, empotramientos rígidos.",
                                   "Concentración de esfuerzos en los cambios de diámetro no incluida."],
                        en_borde_dominio=False, advertencias=_adv(v))
