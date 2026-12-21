"""Salida con contrato uniforme de motor-estatica (#1238)."""
from __future__ import annotations

from . import armadura3d, armaduras, cables, cuerpo3d, cuerpos, friccion, secciones
from .cuerpos import _u
from .schemas import ResultadoArmadura, ResultadoCuerpos, SolicitudArmadura, SolicitudCuerpos
from .schemas_f4 import ResultadoArmadura3D, SolicitudArmadura3D
from .schemas_f3 import ResultadoCable, ResultadoCuerpo3D, ResultadoFriccion, ResultadoSeccion, SolicitudSeccion, \
    SolicitudCuerpo3D

_REF = ("Estática de cuerpos rígidos (equilibrio en el plano, ΣFx = ΣFy = ΣM = 0) y método de las secciones; "
        "curso de Estática, primer eslabón de la secuencia de mecánica (épica #1237)")


def cuerpos_contrato(s: SolicitudCuerpos) -> ResultadoCuerpos:
    valor, kappa = cuerpos.resolver(s)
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
        en_borde_dominio=kappa > cuerpos.SENSIBILIDAD_AVISO,
        advertencias=adv + cuerpos.aviso_sensibilidad(kappa))


def armadura_contrato(s: SolicitudArmadura) -> ResultadoArmadura:
    valor, kappa = armaduras.resolver(s)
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
        en_borde_dominio=kappa > cuerpos.SENSIBILIDAD_AVISO,
        advertencias=adv + cuerpos.aviso_sensibilidad(kappa))


def cable_contrato(s) -> ResultadoCable:
    v = cables.resolver(s)
    sup = ["Cable perfectamente flexible e inextensible: solo resiste tracción a lo largo de su eje.",
           "Solo cargas verticales: la tensión horizontal H es constante."]
    if s.modo == "parabolico":
        sup.append("Carga uniforme por metro horizontal (tablero colgado); el peso propio del cable se desprecia o va en w.")
    if s.modo == "catenaria":
        sup.append("Solo peso propio uniforme por metro de cable." + (" Apoyos a la misma altura y flecha dada."
                   if s.flecha_m is not None else " Longitud del cable dada; apoyos a cualquier altura."))
    return ResultadoCable(valor=v, unidad_si="fuerzas en kN, longitudes en m",
                          ecuacion={"concentradas": "y(x) = cuerda(x) − M(x)/H (viga equivalente); T = H·√(1 + y'²)",
                                    "parabolico": "H = wL²/(8d); y = cuerda − w·x(L − x)/(2H); T = H·√(1 + y'²)",
                                    "catenaria": "y = c·cosh((x − x0)/c) + k; √(S² − h²) = 2c·senh(L/2c); H = w0·c; T = H·cosh((x − x0)/c)"}[s.modo],
                          referencia_normativa=_REF, supuestos=sup, en_borde_dominio=False,
                          advertencias=["No verifica la resistencia del cable, sus anclajes ni su alargamiento elástico."])


def seccion_contrato(s: SolicitudSeccion) -> ResultadoSeccion:
    v = secciones.resolver(s)
    adv = []
    if any(p.hueco for p in s.partes):
        adv.append("El motor no comprueba que cada hueco quede dentro de una parte sólida ni que las partes no se "
                   "superpongan: un traslape se cuenta dos veces.")
    return ResultadoSeccion(valor=v, unidad_si="longitudes en m, áreas en m², inercias en m⁴, módulos en m³",
                            ecuacion="x̄ = ΣAx/ΣA; Ix = Σ(Ix,i + Ai·dy,i²); I1,2 = (Ix+Iy)/2 ± √(((Ix−Iy)/2)² + Ixy²)",
                            referencia_normativa=_REF,
                            supuestos=["Sección bruta, homogénea; para concreto agrietado o secciones compuestas de "
                                       "materiales distintos hace falta la sección transformada (#1239).",
                                       "Polígonos simples (sin autointersección)."],
                            en_borde_dominio=False, advertencias=adv)


def cuerpo3d_contrato(s: SolicitudCuerpo3D) -> ResultadoCuerpo3D:
    v, kappa = cuerpo3d.resolver(s)
    adv = [f"Abstención ({v.abstencion.regla}): {v.abstencion.motivo}"] if v.abstencion else []
    return ResultadoCuerpo3D(valor=v, unidad_si="fuerzas en kN, momentos en kN·m, longitudes en m",
                             ecuacion="ΣF = 0 y ΣM = Σ r × F + ΣM = 0 (6 ecuaciones)", referencia_normativa=_REF,
                             supuestos=["Cuerpo rígido, primer orden.",
                                        "Bisagra: 3 fuerzas y 2 momentos perpendiculares al eje; cojinete: 2 fuerzas "
                                        "perpendiculares al eje (cojinetes alineados que no restringen momentos)."],
                             en_borde_dominio=kappa > cuerpos.SENSIBILIDAD_AVISO,
        advertencias=adv + cuerpos.aviso_sensibilidad(kappa))


def friccion_contrato(s) -> ResultadoFriccion:
    v = friccion.resolver(s)
    adv = ["μ es un dato del par de superficies que declara quien llama; varía mucho con la humedad y el estado de "
           "las superficies."]
    if v.modo == "bloque" and v.se_vuelca_sin_fuerza:
        adv.append("El bloque vuelca por sí solo sobre ese plano (tan θ > b/h).")
    return ResultadoFriccion(valor=v, unidad_si="fuerzas en kN",
                             ecuacion={"bloque": "F ≤ μs·N (Coulomb)", "banda": "T2 = T1·e^(μβ) (Euler-Eytelwein)",
                                       "cuna": "F = μs·N inminente en las tres superficies; ΣFx = ΣFy = 0 por cuerpo"}[v.modo],
                             referencia_normativa=_REF,
                             supuestos={"bloque": ["Fricción seca de Coulomb con coeficiente estático; sin fricción cinética.",
                                                   "Bloque rígido homogéneo con el centro de gravedad en su centro."],
                                        "banda": ["Banda flexible sin masa, deslizamiento inminente."],
                                        "cuna": ["Fricción seca de Coulomb, deslizamiento inminente a la vez en las tres "
                                                 "superficies; el bloque solo se traslada (la pared lo guía, sin vuelco).",
                                                 "Fuerzas concurrentes en cada cuerpo: no se verifica el equilibrio de "
                                                 "momentos ni dónde actúan las normales."]}[v.modo],
                             en_borde_dominio=False, advertencias=adv)


def armadura3d_contrato(s: SolicitudArmadura3D) -> ResultadoArmadura3D:
    valor, kappa = armadura3d.resolver(s)
    adv = [f"Abstención ({valor.abstencion.regla}): {valor.abstencion.motivo}"] if valor.abstencion else []
    return ResultadoArmadura3D(
        valor=valor, unidad_si="fuerzas en kN, longitudes en m",
        ecuacion="Por nudo: ΣFx = ΣFy = ΣFz = 0 con barras biarticuladas de fuerza axial (> 0 tracción)",
        referencia_normativa=_REF,
        supuestos=["Nudos de rótula esférica sin fricción y cargas solo en los nudos: las barras trabajan a fuerza axial.",
                   "No verifica resistencia ni pandeo de las barras."],
        en_borde_dominio=kappa > cuerpos.SENSIBILIDAD_AVISO,
        advertencias=adv + cuerpos.aviso_sensibilidad(kappa))
