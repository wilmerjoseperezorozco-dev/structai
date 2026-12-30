"""
AquaAI — Módulo hidrología: caudal de diseño
Referencia vigente: Resolución 0330/2017 (Art. 135). El RAS 2000 (Res. 1096/2000) fue derogado por la
Res. 0330/2017 (Art. 258); aquí se conserva solo como referencia metodológica histórica.

Implementa:
  1. Tiempo de concentración (Tc):
       - Kirpich (1940)       : calibrado en cuencas rurales de Tennessee de ~1–200 acres (≈ 0,4–81 ha, NO 200 ha) con
                                cauce definido y pendientes de 3–10 % (FDOT 2024; HESS 2024); fuera de eso se advierte (#1090)
       - Témez (1978)         : cuencas medianas, ampliamente usado en Colombia
       - Bransby-Williams     : cuencas rurales planas

  2. Intensidad de diseño (I) via curvas IDF regionales Colombia
       I = a / (Tc^n + b)    [mm/h]

  3. Caudal de diseño — Método Racional:
       Q = C · I · A / 360   [m³/s]   (A en ha, I en mm/h)

Importante: la Res. 0330/2017 (Art. 135) permite el Método Racional solo con áreas de drenaje < 80 ha para
colectores y canales de aguas lluvias; el resultado trae esa verificación. La advertencia de precisión
a partir de 1000 ha es un criterio previo del motor, sin cita normativa. Para cuencas mayores usar un
modelo lluvia-escorrentía (SCS-CN, Santa Bárbara).
"""

import math
from .schemas import (
    HidrologiaRequest,
    HidrologiaResponse,
    MetodoConcentracion,
)
from .verificador_res0330 import verificar_metodo_racional, verificar_periodo_retorno
from .ras2000_tablas import (
    CURVAS_IDF,
    PERIODOS_RETORNO_DISPONIBLES,
    NOTAS_REGIONALES,
)


# ── Tiempos de concentración ───────────────────────────────────────────────────

KIRPICH_AREA_HA = (0.4, 81.0)          # ≈ 1–200 acres (#1090)
KIRPICH_PENDIENTE = (0.03, 0.10)       # 3–10 %
TC_MINIMO_ADOPTADO_MIN = 5.0           # regla interna (#1091)


def _tc_kirpich(L_m: float, S_mm: float) -> float:
    """
    Kirpich (1940): Tc en minutos
        Tc = 0.0195 · (L^0.77) / (S^0.385)
    L en metros, S en m/m (pendiente media)
    Válido para cuencas rurales pequeñas.
    """
    return 0.0195 * (L_m ** 0.77) / (S_mm ** 0.385)


def _tc_temez(L_km: float, S_mm: float) -> float:
    """
    Témez (1978): Tc en horas → convertir a min
        Tc [h] = 0.3 · (L / S^0.25)^0.76
    L en km, S en m/m
    Recomendado por IGEMMET / UNGRD Colombia.
    """
    tc_h = 0.3 * ((L_km / (S_mm ** 0.25)) ** 0.76)
    return tc_h * 60.0


def _tc_bransby(A_km2: float, L_km: float, S_mm: float) -> float:
    """
    Bransby-Williams: Tc en minutos
        Tc = 14.6 · L / (A^0.1 · S^0.2)
    L en km, A en km², S en m/m
    Adecuado para cuencas rurales planas.
    """
    return 14.6 * L_km / ((A_km2 ** 0.1) * (S_mm ** 0.2))


# ── Intensidad IDF ────────────────────────────────────────────────────────────

def _intensidad_idf(region: str, TR: int, Tc_min: float) -> tuple[float, dict]:
    """
    Calcula intensidad I (mm/h) de la curva IDF regional para el TR y Tc dados.
    Si TR no está en la tabla se usa el TR tabulado inmediato superior (conservador; queda en TR_usado).
    """
    idf_region = CURVAS_IDF.get(region)
    if idf_region is None:
        raise ValueError(
            f"Región IDF '{region}' no reconocida. "
            f"Opciones: {list(CURVAS_IDF.keys())}"
        )

    # #843: el núcleo no confía en el esquema (callers Python): TR entero, dentro de [mín, máx] tabulado.
    # Antes, TR <= 0 caía en la curva de 2 años y TR > máx saturaba en la de 100 sin aviso.
    tabla = sorted(PERIODOS_RETORNO_DISPONIBLES)
    if isinstance(TR, bool) or not isinstance(TR, int):
        raise ValueError(f"Período de retorno debe ser un entero de años; se recibió {TR!r}")
    if not tabla[0] <= TR <= tabla[-1]:
        raise ValueError(
            f"Período de retorno {TR} años fuera del dominio tabulado [{tabla[0]}, {tabla[-1]}] años: "
            "no se sustituye por otra curva ni se extrapola."
        )
    # Seleccionar TR más cercano por arriba (conservador)
    TR_usar = next(t for t in tabla if t >= TR)
    coef = idf_region[TR_usar]
    a, b, n = coef["a"], coef["b"], coef["n"]

    # Fórmula: I = a / (Tc^n + b)
    I = a / ((Tc_min ** n) + b)
    return I, {"TR_usado": TR_usar, "a": a, "b": b, "n": n, "formula": f"I = {a} / (Tc^{n} + {b})"}


def _intensidad_estacion(c, Tc_min: float) -> tuple[float, dict]:
    """I = C1/(D + X0)^C2 con la curva declarada; no extrapola fuera de las duraciones con las que se ajustó."""
    if not c.duracion_min_min <= Tc_min <= c.duracion_max_min:
        raise ValueError(f"Tc = {Tc_min:.1f} min está fuera de las duraciones de la curva ({c.duracion_min_min:g} a "
                         f"{c.duracion_max_min:g} min): no se extrapola")
    i = c.c1 / (Tc_min + c.x0) ** c.c2
    return i, {"TR_usado": c.periodo_retorno_anos, "c1": c.c1, "x0": c.x0, "c2": c.c2,
                         "formula": f"I = {c.c1:g} / (D + {c.x0:g})^{c.c2:g}"}


def _legible(i: float) -> float:
    """Intensidad para mostrar. El cálculo usa el valor completo: redondear antes a 2 decimales dejaba en cero una lluvia débil (#1198)."""
    return round(i, 2) if i >= 1 else float(f"{i:.4g}")


def _redondear(x: float, decimales: int) -> float:
    """Redondea sin borrar un caudal pequeño (#139: 0,0004 L/s salía como 0): si el redondeo cambia el valor más de 1 en 10.000,
    se dan cuatro cifras significativas."""
    r = round(x, decimales)
    return r if abs(r - x) <= 1e-4 * abs(x) else float(f"{x:.4g}")


# ── Motor principal ───────────────────────────────────────────────────────────

def calcular_hidrologia(req: HidrologiaRequest) -> HidrologiaResponse:
    A_ha  = req.area_cuenca_ha
    L_m   = req.longitud_cauce_m
    S     = req.pendiente_media   # m/m
    TR    = req.periodo_retorno
    C     = req.coeficiente_escorrentia
    curva = req.curva_idf
    if (curva is None) == (req.region_idf is None):
        raise ValueError("Declare la curva de la estación (curva_idf) o una región ilustrativa (region_idf), no ambas ni ninguna")
    region = req.region_idf.lower().replace(" ", "_") if curva is None else ""

    if curva is not None:
        if curva.periodo_retorno_anos != TR:
            raise ValueError(f"La curva declarada es para {curva.periodo_retorno_anos} años y se pidió un período de retorno de "
                             f"{TR}: use los coeficientes de {TR} años")
    elif not req.acepta_idf_referencial:
        raise ValueError(
            "Las curvas IDF embebidas son de referencia/ilustrativas, sin cita verificable a un estudio "
            "IDEAM/UNGRD; el diseño pluvial requiere curvas IDF de la estación representativa (Res. 0330/2017 Art. 135). "
            "Use la curva oficial o ponga acepta_idf_referencial=True para reconocer que el resultado "
            "NO es dimensionable."
        )
    if curva is None and req.periodo_retorno > max(PERIODOS_RETORNO_DISPONIBLES):
        raise ValueError(
            f"Período de retorno {req.periodo_retorno} años excede el máximo tabulado "
            f"({max(PERIODOS_RETORNO_DISPONIBLES)} años): no se extrapola en silencio."
        )
    if isinstance(TR, bool) or not isinstance(TR, int) or TR < min(PERIODOS_RETORNO_DISPONIBLES):
        raise ValueError(
            f"Período de retorno {TR!r} inválido: debe ser un entero >= {min(PERIODOS_RETORNO_DISPONIBLES)} años "
            "(mínimo tabulado; #843)."
        )

    # Advertencia cuenca grande
    advertencia_cuenca = ""
    if A_ha > 1000:
        advertencia_cuenca = (
            f"⚠ Área {A_ha} ha > 1000 ha: el Método Racional pierde precisión. "
            "Se recomienda SCS-CN o Santa Bárbara para esta escala."
        )

    # Conversiones
    L_km  = L_m / 1000.0
    A_km2 = A_ha / 100.0

    # 1. Tiempo de concentración
    metodo_tc = req.metodo_tc
    if metodo_tc == MetodoConcentracion.KIRPICH:
        Tc = _tc_kirpich(L_m, S)
        metodo_usado = "Kirpich (1940)"
    elif metodo_tc == MetodoConcentracion.TEMEZ:
        Tc = _tc_temez(L_km, S)
        metodo_usado = "Témez (1978)"
    elif metodo_tc == MetodoConcentracion.BRANSBY:
        Tc = _tc_bransby(A_km2, L_km, S)
        metodo_usado = "Bransby-Williams"
    else:
        raise ValueError(f"Método de Tc no reconocido: {metodo_tc}")

    Tc_calculado = Tc
    adv_tc: list[str] = []
    if metodo_tc == MetodoConcentracion.KIRPICH:
        # #1090: rango de calibración (≈ 1–200 acres, pendientes 3–10 %); se advierte la extrapolación, no se bloquea
        if not KIRPICH_AREA_HA[0] <= A_ha <= KIRPICH_AREA_HA[1]:
            adv_tc.append(f"Kirpich se calibró en cuencas de ≈ {KIRPICH_AREA_HA[0]:g}–{KIRPICH_AREA_HA[1]:g} ha (1–200 acres); "
                          f"A = {A_ha:g} ha es una extrapolación: compare con otro método de Tc (Art. 135).")
        if not KIRPICH_PENDIENTE[0] <= S <= KIRPICH_PENDIENTE[1]:
            adv_tc.append(f"Kirpich se calibró con pendientes de {KIRPICH_PENDIENTE[0] * 100:g}–{KIRPICH_PENDIENTE[1] * 100:g} %; "
                          f"S = {S * 100:.2f} % es una extrapolación.")
    # #1091: Tc mínimo de 5 min = decisión de implementación de StructAI (evita intensidades de la IDF fuera de su rango
    # corto); NO es un requisito literal del Art. 135, que pide simular mínimos entre 3 y 10 min (ver sensibilidad_tc).
    Tc = max(Tc, TC_MINIMO_ADOPTADO_MIN)
    criterio_tc = (f"Tc calculado {Tc_calculado:.2f} min < {TC_MINIMO_ADOPTADO_MIN:g} min: se adopta {TC_MINIMO_ADOPTADO_MIN:g} min "
                   "(regla interna de StructAI, no literal del Art. 135; ver sensibilidad con 3 y 10 min)"
                   if Tc_calculado < TC_MINIMO_ADOPTADO_MIN else None)

    # 2. Intensidad de diseño
    I, params_idf = _intensidad_idf(region, TR, Tc) if curva is None else _intensidad_estacion(curva, Tc)
    TR_aplicado = params_idf["TR_usado"]
    criterio_tr = (None if TR_aplicado == TR else
                   f"TR solicitado {TR} años no está tabulado: se aplica la curva de {TR_aplicado} años "
                   "(siguiente superior, conservadora); el caudal corresponde a TR = "
                   f"{TR_aplicado} años, no a {TR}")

    # 3. Caudal de diseño — Método Racional
    # Q [m³/s] = C · I [mm/h] · A [ha] / 360
    Q_m3s = (C * I * A_ha) / 360.0
    Q_ls  = Q_m3s * 1000.0

    formula_racional = (
        f"Q = C·I·A/360 = {C}·{_legible(I)}·{A_ha}/360 = {_redondear(Q_m3s, 4):g} m³/s = {_redondear(Q_ls, 2):g} L/s"
    )

    # Art. 135 Res. 0330/2017: simular con Tc mínimos de 3 y 10 min y evaluar la incidencia (el caudal principal no cambia)
    sensibilidad, sin_sensibilidad = {}, []
    for clave, tc_min in (("tc_3_min", 3.0), ("tc_10_min", 10.0)):
        tc_s = max(Tc_calculado, tc_min)
        if curva is not None and not curva.duracion_min_min <= tc_s <= curva.duracion_max_min:
            sin_sensibilidad.append(f"{tc_min:g} min")
            adv_tc.append(f"Sensibilidad del Art. 135 con Tc = {tc_s:g} min no evaluada: queda fuera de las duraciones de la curva.")
            continue
        i_s, _ = _intensidad_idf(region, TR, tc_s) if curva is None else _intensidad_estacion(curva, tc_s)
        q_s = (C * i_s * A_ha) / 360.0
        sensibilidad[clave] = {"tc_min": round(tc_s, 2), "intensidad_mm_h": _legible(i_s), "caudal_m3s": _redondear(q_s, 5),
                               "variacion_caudal_pct": round((q_s / Q_m3s - 1.0) * 100.0, 2)}

    verificaciones = [verificar_metodo_racional(A_ha)]
    v_tr = verificar_periodo_retorno(TR_aplicado, req.tipo_tramo, A_ha)          # #742: siempre presente, «no_evaluado» sin tramo
    verificaciones.append(v_tr)
    conformidad_tr = {"cumple": "cumple", "no_cumple": "no_cumple"}.get(v_tr.estado, "no_evaluada")

    if curva is None:
        estado_idf = "NO_DIMENSIONABLE"
        fuente_idf = f"Curva ilustrativa de la región {region}, sin estación, período de datos ni fuente verificable"
        adv_idf = ["NO DIMENSIONABLE: se usó una curva IDF ilustrativa sin fuente verificable. El caudal no sirve para diseñar; "
                   "use la curva de la estación representativa (Res. 0330/2017, Art. 135)."]
    else:
        estado_idf = "FUENTE_DECLARADA"
        fuente_idf = (f"Estación {curva.estacion}; datos {curva.periodo_datos}; ajuste: {curva.metodo_ajuste}; {curva.fuente}; "
                      f"válida de {curva.duracion_min_min:g} a {curva.duracion_max_min:g} min")
        adv_idf = ["La procedencia de la curva IDF la declaró el usuario; StructAI no la comprobó contra la fuente."]
    razones = ["Curva IDF ilustrativa, sin fuente verificable."] if curva is None else []
    razones += [v.detalle for v in verificaciones if v.estado == "no_cumple"]
    if razones:
        estado_diseno = "NO_APTO"
    elif v_tr.estado == "no_evaluado":
        estado_diseno, razones = "INCOMPLETO", [v_tr.detalle]
    else:
        estado_diseno, razones = "APTO_CONDICIONADO", ["Falta comprobar la curva declarada contra su fuente."]
        razones += [a for a in adv_tc if not a.startswith("Sensibilidad")]          # p. ej. Kirpich fuera de su rango (#1090)
        if sin_sensibilidad:
            razones.append(f"Falta la sensibilidad del Art. 135 con Tc mínimo de {' y '.join(sin_sensibilidad)}: la curva no cubre esa duración.")
    adv_norma = [f"NO USAR PARA DISEÑAR: {v.detalle}" for v in verificaciones if v.estado == "no_cumple"]
    advertencias = adv_norma + adv_idf + ([advertencia_cuenca] if advertencia_cuenca else []) + adv_tc
    advertencias += [x for x in (criterio_tc, criterio_tr) if x]

    nota_region = NOTAS_REGIONALES.get(region, "")
    if advertencia_cuenca:
        nota_region = advertencia_cuenca + " | " + nota_region

    return HidrologiaResponse(
        tiempo_concentracion_min=round(Tc, 2),
        tiempo_concentracion_calculado_min=round(Tc_calculado, 2),
        tiempo_concentracion_adoptado_min=round(Tc, 2),
        criterio_tc_adoptado=criterio_tc,
        advertencias_tc=adv_tc,
        intensidad_mm_h=_legible(I),
        periodo_retorno_solicitado_anos=TR,
        conformidad_periodo_retorno=conformidad_tr,
        periodo_retorno_aplicado_anos=TR_aplicado,
        criterio_periodo_retorno=criterio_tr,
        estado_idf=estado_idf,
        estado_diseno=estado_diseno,
        razones_estado_diseno=razones,
        fuente_idf=fuente_idf,
        advertencias=advertencias,
        caudal_diseno_m3s=_redondear(Q_m3s, 5),
        caudal_diseno_ls=_redondear(Q_ls, 2),
        metodo_tc_usado=metodo_usado,
        parametros_idf=params_idf,
        formula_racional=formula_racional,
        notas_region=nota_region,
        verificaciones_normativas=verificaciones,
        sensibilidad_tc=sensibilidad,
    )
