"""Losa aligerada (nervada) en una dirección: NSR-10 C.8.13, C.9.5(a), C.13.5.5.3 y C.7.13.2.1 (refs #122, #445).

Hasta aquí StructAI solo daba el PESO de una aligerada (motor de cargas). Este módulo verifica la geometría de la norma y
diseña nervio, loseta y riostras. Fuera del dominio de C.13.5.5.3 no calcula y dice por qué.
"""
from __future__ import annotations

import math
from typing import Annotated, List, Literal, Optional

from pydantic import Field

from . import losas_comunes as lc
from . import schemas_salida as sal
from .flecha_losa import ValorFlechaLosa, flecha_del_diseno
from .losa_maciza import L_SOBRE_D_MAX, RAZON_VANOS_MAX, VOLADIZO_MAX, Apoyo, momentos_coeficientes

_H_MIN = {"simple": 16.0, "un_extremo": 18.5, "ambos": 21.0, "voladizo": 8.0}      # Tabla C.9.5(a), losas nervadas


class SolicitudLosaNervada(lc.Entrada):
    luces_libres_m: List[Annotated[float, Field(ge=1, le=15, allow_inf_nan=False)]] = Field(
        ..., min_length=1, max_length=20, description="Luz libre de cada vano en la dirección de los nervios (m)")
    apoyo_extremo: Apoyo = Field(..., description="simple: no restringido; viga_borde o columna: monolítico con el apoyo")
    voladizo_m: float = Field(0.0, ge=0, le=5, description="Voladizo libre en un extremo; 0 si no hay")
    ancho_apoyos_mm: float = Field(300, ge=100, le=1500)
    altura_total_mm: float = Field(..., ge=120, le=1000, description="Loseta más nervio, sin la torta inferior de acabado")
    loseta_superior_mm: float = Field(..., ge=30, le=200)
    loseta_inferior_mm: float = Field(0.0, ge=0, le=100, description="Torta inferior: solo cuenta como peso, no como resistencia")
    ancho_nervio_mm: float = Field(..., ge=60, le=500, description="El menor ancho del nervio")
    separacion_nervios_mm: float = Field(..., ge=200, le=3000, description="Entre ejes")
    aligeramiento: Literal["removible_o_liviano", "arcilla_o_concreto"] = Field(
        ..., description="removible_o_liviano: icopor, guadua, casetón o formaleta (C.8.13.6); arcilla_o_concreto: bloque "
                         "permanente con resistencia ≥ f'c (C.8.13.5)")
    aligerante_kn_m2: float = Field(..., ge=0, le=5, description="Peso del aligerante por m² de planta; 0 si se retira")
    carga_muerta_adicional_kn_m2: float = Field(..., ge=0, le=50, description="Acabados y muros, sin el peso propio")
    carga_viva_kn_m2: float = Field(..., gt=0, le=50)
    fc_mpa: float = Field(..., ge=21, le=56)
    fy_mpa: float = Field(..., ge=240, le=550)
    recubrimiento_mm: float = Field(20, ge=20, le=75, description="Libre hasta la barra longitudinal; con estribo, súmele su diámetro")
    soporta_particiones_fragiles: bool = Field(False, description="Si es True la tabla C.9.5(a) no basta (C.9.5.2.1)")
    fraccion_viva_permanente: Optional[float] = Field(None, ge=0, le=1, description="Si la da y la tabla C.9.5(a) no basta, se "
                                                      "calcula la flecha (C.9.5.2)")


class Riostras(sal._Valor):
    separacion_libre_maxima_mm: float = Field(description="C.8.13.3.1: 10 veces el espesor total, sin pasar de 4 m")
    cantidad_por_vano: List[int]
    carga_mayorada_sobre_apoyo_kn: float = Field(description="Carga aferente sobre la viga donde llega la riostra: el doble de la "
                                                             "carga total de un nervio típico (C.8.13.3.3), en el vano mayor")


class ValorLosaNervada(sal._Valor):
    factible: bool = Field(description="Cumple geometría, flexión, cortante, loseta y espesor mínimo por deflexión")
    motivos_no_factible: List[str]
    altura_total_mm: float
    altura_minima_tabla_mm: float
    estado_deflexion: Literal["cumple_por_espesor_minimo", "pendiente", "cumple_calculada", "no_cumple_calculada"]
    flecha: Optional[ValorFlechaLosa] = Field(None, description="Solo si hizo falta calcularla")
    concreto_m3_m2: float = Field(description="Por m² de losa, sin vigas ni desperdicio")
    aligerante_m3_m2: float = Field(description="Volumen de bloque o casetón por m², descontando los nervios")
    peso_propio_kn_m2: float
    carga_muerta_kn_m2: float
    wu_kn_m2: float
    wu_nervio_kn_m: float
    geometria: List[lc.Comprobacion]
    flexion: List[lc.RefuerzoNervio]
    cortante: List[lc.CortanteNervio]
    loseta: Optional[lc.RefuerzoLoseta] = None
    riostras: Riostras
    conducto_maximo_en_loseta_mm: float = Field(description="C.8.13.7: la loseta debe medir al menos 25 mm más que el conducto (interior, no expuesto)")


class ResultadoLosaNervada(sal.ResultadoMotor):
    valor: ValorLosaNervada


def peso_propio(h, loseta, inferior, bw, s, aligerante) -> float:
    return lc.GAMMA * (loseta + inferior + (h - loseta) * bw / s) / 1000 + aligerante


def losa_nervada(s: SolicitudLosaNervada) -> ResultadoLosaNervada:
    ln, n, h = s.luces_libres_m, len(s.luces_libres_m), s.altura_total_mm
    if s.loseta_superior_mm >= h:
        raise ValueError("La loseta debe ser más delgada que la altura total de la losa.")
    if s.ancho_nervio_mm >= s.separacion_nervios_mm:
        raise ValueError("El ancho del nervio debe ser menor que la separación entre ejes.")
    fy_f = 0.4 + s.fy_mpa / 700
    hmin = []
    for i, x in enumerate(ln):
        if n == 1:
            caso = "simple" if s.apoyo_extremo == "simple" else "ambos"
        else:
            caso = "un_extremo" if i in (0, n - 1) else "ambos"
        hmin.append((x * 1000 + s.ancho_apoyos_mm) / _H_MIN[caso] * fy_f)
    if s.voladizo_m > 0:
        hmin.append(s.voladizo_m * 1000 / _H_MIN["voladizo"] * fy_f)
    h_min = max(hmin)
    pp = peso_propio(h, s.loseta_superior_mm, s.loseta_inferior_mm, s.ancho_nervio_mm, s.separacion_nervios_mm, s.aligerante_kn_m2)
    d_m = pp + s.carga_muerta_adicional_kn_m2
    wu = max(1.4 * d_m, 1.2 * d_m + 1.6 * s.carga_viva_kn_m2)
    sep_m = s.separacion_nervios_mm / 1000
    w = wu * sep_m
    if n == 1 and s.apoyo_extremo != "simple":
        raise ValueError("Un solo vano monolítico con sus apoyos: los coeficientes de C.13.5.5.3 exigen dos o más vanos. "
                         "Use un análisis elástico.")
    if n > 1:
        razon = max(max(a, b) / min(a, b) for a, b in zip(ln, ln[1:]))
        if razon > RAZON_VANOS_MAX + 1e-12:
            raise ValueError(f"Vanos adyacentes con razón {razon:.2f} > 1,2: no se cumple C.13.5.5.3 (b). Use un análisis elástico.")
        if s.carga_viva_kn_m2 > L_SOBRE_D_MAX * d_m + 1e-12:
            raise ValueError("La carga viva supera 3 veces la muerta: no se cumple C.13.5.5.3 (d). Use un análisis elástico.")
    if s.voladizo_m > VOLADIZO_MAX * min(ln[0], ln[-1]) + 1e-12:
        raise ValueError(f"El voladizo pasa de {VOLADIZO_MAX:g} veces el vano extremo: puede levantar o invertir ese vano. Use un "
                         "análisis elástico.")

    avisos: List[str] = []
    geo = lc.comprobaciones_nervadas(1, h, s.loseta_superior_mm, s.ancho_nervio_mm, s.separacion_nervios_mm,
                                     s.aligeramiento == "arcilla_o_concreto")
    motivos = [f"{g.nombre}: {g.valor:.0f} {g.unidad} frente a {'mínimo' if g.sentido == 'min' else 'máximo'} {g.limite:.0f} "
               f"({g.norma})." for g in geo if not g.cumple]
    if any(not g.cumple for g in geo[:3]):
        avisos.append("Fuera de C.8.13.1 a C.8.13.3 la losa no es «nervada» para la norma: se diseña como losas y vigas "
                      "(C.8.13.4), sin el 10 % extra de cortante.")
    deflexion = "cumple_por_espesor_minimo"
    if s.soporta_particiones_fragiles or h < h_min - 1e-9:
        deflexion = "pendiente"

    # Ala efectiva C.8.12.2: 1/4 de la luz, 8 veces la loseta a cada lado y mitad de la distancia libre
    ln_min = min(ln) * 1000
    bf = min(s.separacion_nervios_mm, ln_min / 4, s.ancho_nervio_mm + 16 * s.loseta_superior_mm)
    nerv = lc.Nervio(bf=max(bf, s.ancho_nervio_mm), hf=s.loseta_superior_mm, bw=s.ancho_nervio_mm, h=h, fc=s.fc_mpa,
                     fy=s.fy_mpa, recubrimiento=s.recubrimiento_mm)
    if n == 1:
        l_ef = min(ln[0] + h / 1000, ln[0] + s.ancho_apoyos_mm / 1000)              # C.8.9.1
        mom = [("vano 1, positivo", 8.0, l_ef)]
        cort = [("vano 1, cara izquierda", 1.0, ln[0]), ("vano 1, cara derecha", 1.0, ln[0])]
    else:
        mom, cort = momentos_coeficientes(ln, s.apoyo_extremo)
    if s.voladizo_m > 0:
        mom = mom + [("voladizo, negativo", 2.0, s.voladizo_m)]
        cort = cort + [("voladizo, cara del apoyo", 2.0, s.voladizo_m)]
        avisos.append("Voladizo con carga uniforme: la baranda, los muros en la punta y las cargas concentradas no están incluidos.")
    flex = [lc.disenar_nervio(u, w * l_ * l_ / den, nerv, negativo="negativo" in u) for u, den, l_ in mom]
    motivos += [f"{f.ubicacion}: {f.motivo_no_factible}" for f in flex if f.motivo_no_factible]
    ds = [f.d_mm for f in flex if f.d_mm is not None]
    d_v = min(ds) if ds else h - s.recubrimiento_mm - 12.7
    en_norma = all(g.cumple for g in geo[:3])
    cortes = [lc.cortante_nervio(u, max(f * w * l_ / 2 - w * d_v / 1000, 0.0), d_v, nerv,
                                 lc.FACTOR_VC_NERVIO if en_norma else 1.0) for u, f, l_ in cort]
    motivos += [f"{c.ubicacion}: el nervio no resiste el cortante; ensánchelo o macice la zona junto al apoyo."
                for c in cortes if not c.cumple]
    if any(c.estribo_3_dos_ramas_cada_mm for c in cortes):
        avisos.append("Algún nervio necesita estribos cerca del apoyo; la otra salida es macizar esa franja.")

    libre = s.separacion_nervios_mm - s.ancho_nervio_mm
    wu_loseta_d = lc.GAMMA * s.loseta_superior_mm / 1000 + s.carga_muerta_adicional_kn_m2
    los = lc.refuerzo_loseta(s.loseta_superior_mm, libre, max(1.4 * wu_loseta_d, 1.2 * wu_loseta_d + 1.6 * s.carga_viva_kn_m2),
                             s.fc_mpa, min(s.fy_mpa, 420.0))
    if los.malla_diametro_mm is None:
        motivos.append(f"Loseta: {los.gobierna}.")
    detalle = None
    if deflexion == "pendiente" and s.fraccion_viva_permanente is not None and s.voladizo_m == 0 and all(f.as_provista_mm2 for f in flex):
        detalle = flecha_del_diseno(
            {"tipo": "nervada", "altura_total_mm": h, "loseta_superior_mm": s.loseta_superior_mm, "ancho_nervio_mm": s.ancho_nervio_mm,
             "separacion_nervios_mm": s.separacion_nervios_mm}, [x + s.ancho_apoyos_mm / 1000 for x in ln],
            [f.as_provista_mm2 for f in flex if "positivo" in f.ubicacion], [f.as_provista_mm2 for f in flex if "interior), negativo" in f.ubicacion],
            h - d_v, d_m, s.carga_viva_kn_m2, s.fraccion_viva_permanente, s.soporta_particiones_fragiles, s.fc_mpa).valor
        deflexion = "cumple_calculada" if detalle.cumple else "no_cumple_calculada"
    if deflexion == "pendiente":
        motivos.append(f"Deflexión pendiente: altura {h:.0f} mm, mínima de tabla {h_min:.0f} mm"
                       + (", y soporta particiones frágiles" if s.soporta_particiones_fragiles else "")
                       + "; C.9.5.2 exige calcularla: dé fraccion_viva_permanente (con voladizo, aparte).")
    elif deflexion == "no_cumple_calculada":
        motivos.append(f"Deflexión: no cumple la Tabla C.9.5(b) en el vano {detalle.vano_critico}.")
    s_r = min(10 * h, 4000.0)
    cant = [max(0, math.ceil((x * 1000 + s.ancho_nervio_mm) / (s_r + s.ancho_nervio_mm) - 1e-9) - 1) for x in ln]
    rios = Riostras(separacion_libre_maxima_mm=s_r, cantidad_por_vano=cant,
                    carga_mayorada_sobre_apoyo_kn=2 * w * max(ln))
    valor = ValorLosaNervada(
        factible=not motivos, motivos_no_factible=motivos, altura_total_mm=h, altura_minima_tabla_mm=h_min,
        estado_deflexion=deflexion, flecha=detalle, concreto_m3_m2=(pp - s.aligerante_kn_m2) / lc.GAMMA,
        aligerante_m3_m2=(h - s.loseta_superior_mm) * (1 - s.ancho_nervio_mm / s.separacion_nervios_mm) / 1000, peso_propio_kn_m2=pp, carga_muerta_kn_m2=d_m, wu_kn_m2=wu, wu_nervio_kn_m=w, geometria=geo,
        flexion=flex, cortante=cortes, loseta=los, riostras=rios,
        conducto_maximo_en_loseta_mm=max(0.0, min(s.loseta_superior_mm - 25, h / 3)))
    return ResultadoLosaNervada(
        valor=valor, unidad_si="mm, mm², kN, kN·m, kN/m²",
        ecuacion="Mu = wu·s·ℓn²/C (C.13.5.5.3); φMn de sección T; φVc = 0,75·1,10·0,17·√f'c·bw·d (C.8.13.8, C.11-3)",
        referencia_normativa="NSR-10 C.7.12, C.7.13.2.1, C.8.12.2, C.8.13, C.9.5(a), C.10.5, C.11, C.13.5.5.3, C.21.11.6",
        supuestos=["Carga uniforme; un muro pesado paralelo a los nervios exige nervio doble o viga: no se verifica.",
                   "La torta inferior cuenta como peso y no como resistencia.",
                   "La loseta lleva la malla a media altura y se calcula continua sobre los nervios (wu·c²/12).",
                   "Integridad (C.7.13.2.1): al menos una barra inferior continua por nervio, con traslapo clase B, y gancho estándar "
                   "en los apoyos no continuos.",
                   "Los nervios no cuentan como parte del sistema sísmico (C.8.13.1): las vigas paralelas a ellos se diseñan aparte.",
                   lc.FIRMA],
        en_borde_dominio=bool(motivos), advertencias=avisos + motivos)
