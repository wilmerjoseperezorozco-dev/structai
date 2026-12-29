"""
Motor de Cargas — NSR-10 Títulos A y B
Zona: Departamento del Atlántico (Colombia)
Unidades: mm, N, MPa
"""
from __future__ import annotations
import math


ZONA_SISMICA_ATLANTICO: dict = {
    "Aa":    0.15,
    "Av":    0.20,
    "Fa":    1.20,
    "Fv":    1.80,
    "I":     1.00,
    "R":     5.00,
    "Ct":    0.047,
    "alpha": 0.9,
}

CARGAS_GRAVEDAD_DEFAULT: dict = {
    "peso_propio_losa":       4.80,
    "carga_muerta_adicional": 1.50,
    "carga_viva_piso":        2.00,
    "tributaria_viga":        4.00,
    "numero_pisos":           3,
}


def _espectro(p: dict) -> dict:
    """Espectro elastico de aceleraciones NSR-10 A.2.6 (formulas
    verbatim, ver NSR10-A2-A_2_6_r1/r2/r3 en nsr10_chunks). Corregido
    2026-09-30: la version anterior usaba la convencion ASCE7/IBC
    (SDS/SD1/T0=0.2*SD1/SDS/Ts=SD1/SDS) en vez de las ecuaciones
    oficiales colombianas -- daba un periodo de transicion
    Ts=0.40*Av*Fv/(Aa*Fa), distinto del TC=0.48*Av*Fv/(Aa*Fa) real
    (ecuacion A.2.6-2), y omitia el factor 1.2 de la ecuacion A.2.6-1
    (Sa=1.2*Av*Fv*I/T), subestimando Sa hasta ~17% para periodos largos
    -- un error del lado inseguro (no conservador) para edificios de
    periodo medio/alto, justo donde mas importa. Los nombres de campo
    (SDS/SD1/T0/Ts) se mantienen por compatibilidad con EspectroDiseno
    (schema real de /estructural/analizar-nudo), pero SD1 y Ts ahora
    contienen los valores NSR-10 correctos (1.2*Av*Fv*I y TC), no los
    de la convencion estadounidense.

    La rama T<T0 (ecuaciones A.2.6-6/7) es exclusiva de modos SUPERIORES
    en analisis dinamico segun el propio texto verificado de la norma
    (NSR10-A2-A_2_6_r3: "solo para modos diferentes al fundamental") --
    no se usa en _sa(), donde T es el periodo FUNDAMENTAL para fuerza
    estatica equivalente. T0 se calcula con su formula real (A.2.6-6)
    solo por completitud del schema, no se aplica como rama en _sa().
    TL (A.2.6-4) es la rama de periodo largo, ausente antes -- ahora
    implementada (ecuacion A.2.6-5)."""
    Aa, Av, Fa, Fv, I = p["Aa"], p["Av"], p["Fa"], p["Fv"], p["I"]
    SDS = 2.5 * Aa * Fa * I
    SD1 = 1.2 * Av * Fv * I
    T0  = 0.1 * Av * Fv / (Aa * Fa)   # A.2.6-6 (pág. 70) -- informativo, no usado en _sa(); L2c-07 (#559) corrigió el cociente invertido
    Ts  = 0.48 * Av * Fv / (Aa * Fa)  # TC real, A.2.6-2
    TL  = 2.4 * Fv                    # A.2.6-4
    return {"SDS": SDS, "SD1": SD1, "T0": T0, "Ts": Ts, "TL": TL}


def _eta_amortiguamiento(xi_pct: float) -> float:
    """Factor de correccion por amortiguamiento del Eurocodigo 8 (EN
    1998-1 SS3.2.2.2, verificado en vivo 2026-09-30 contra
    eurocodeapplied.com) -- NSR-10 A.2.6 no tiene ningun mecanismo
    nativo equivalente, asume 5% de amortiguamiento critico fijo
    siempre (ver issue #75). Extension de ingenieria NO normativa,
    pensada para aislamiento sismico/disipadores de energia donde el
    amortiguamiento real difiere del 5% estandar -- StructAI no calcula
    ese xi_pct, debe venir de un estudio aparte del usuario.

    eta = max(sqrt(10/(5+xi_pct)), 0.55)

    Con xi_pct=5.0 (caso normal, sin aislamiento) da exactamente 1.0 --
    el espectro no cambia, cero regresion para el 99% de los usuarios
    que nunca pasan este parametro."""
    return max((10.0 / (5.0 + xi_pct)) ** 0.5, 0.55)


# Tabla N.5 de la NTE E.031 "Aislamiento Sismico" de Peru (DS-030-2019-VIVIENDA,
# El Peruano, 6-nov-2019) -- misma familia normativa que ASCE/SEI 7-05 y FEMA 450,
# los DOS documentos que NSR-10 A.3.8.1 exige textualmente para aislamiento sismico
# en Colombia (verificado contra nsr10_chunks, ids NSR10-A-A_3_8_aislamiento_sismico_base_p1-p4,
# issue #77). A diferencia de eta (Eurocodigo, issue #75, extension NO normativa),
# esta tabla SI es trazable a lo que la norma colombiana nombra por documento y
# edicion -- aunque no se confirmo byte a byte contra el PDF original de ASCE 7-05/
# FEMA 450 (escaneos sin capa de texto, sin acceso), solo contra esta fuente
# primaria legible de la misma familia normativa.
_TABLA_B_AMORTIGUAMIENTO: tuple[tuple[float, float], ...] = (
    (2.0, 0.8),
    (5.0, 1.0),
    (10.0, 1.2),
    (20.0, 1.5),
    (30.0, 1.7),
    (40.0, 1.9),
)


def _factor_B_amortiguamiento(xi_pct: float) -> float:
    """Factor B de ASCE 7-05/FEMA 450 (via Tabla N.5 de Peru E.031, issue #77)
    -- interpolacion lineal entre puntos de la tabla, tal como la propia norma
    indica ("para valores intermedios... se obtendra por interpolacion
    lineal"). Fuera de la tabla (xi_pct<2% o >40%) se clampea al extremo mas
    cercano (0.8/1.9) en vez de extrapolar, porque la norma no define esos
    rangos.

    Con xi_pct=5.0 (default, caso normal) da exactamente 1.0 -- mismo
    contrato de cero-regresion que _eta_amortiguamiento(). Se usa como
    DIVISOR de Sa (Sa_efectivo = Sa_5% / B), no como multiplicador --
    convencion real de la tabla (B=razon entre Sa al 5% y Sa al
    amortiguamiento efectivo)."""
    if xi_pct <= _TABLA_B_AMORTIGUAMIENTO[0][0]:
        return _TABLA_B_AMORTIGUAMIENTO[0][1]
    if xi_pct >= _TABLA_B_AMORTIGUAMIENTO[-1][0]:
        return _TABLA_B_AMORTIGUAMIENTO[-1][1]
    for (xi_lo, b_lo), (xi_hi, b_hi) in zip(_TABLA_B_AMORTIGUAMIENTO, _TABLA_B_AMORTIGUAMIENTO[1:]):
        if xi_lo <= xi_pct <= xi_hi:
            frac = (xi_pct - xi_lo) / (xi_hi - xi_lo)
            return b_lo + frac * (b_hi - b_lo)
    raise AssertionError("xi_pct fuera de rango tras los chequeos de clamp -- no deberia ocurrir")


def _sa(T: float, esp: dict, xi_pct: float = 5.0, metodo_amortiguamiento: str = "eurocodigo") -> float:
    """T es el periodo fundamental -- la rama T<T0 no aplica (ver
    docstring de _espectro). T<=Ts(=TC real): meseta constante
    (A.2.6-3). Ts<T<=TL: rama descendente 1/T (A.2.6-1). T>TL: rama de
    periodo largo 1/T^2 (A.2.6-5). xi_pct escala las 3 ramas -- con el
    default 5.0 el factor es exactamente 1.0 sin importar el metodo.

    metodo_amortiguamiento (issue #77) elige COMO se escala:
    - "eurocodigo" (default, issue #75): multiplica por
      _eta_amortiguamiento(xi_pct) -- extension de ingenieria NO
      normativa, NSR-10 no reconoce Eurocodigo 8.
    - "asce_fema": divide por _factor_B_amortiguamiento(xi_pct) -- SI
      trazable a NSR-10 A.3.8.1, que exige literalmente ASCE/SEI 7-05 o
      FEMA 450 para aislamiento sismico en Colombia."""
    if metodo_amortiguamiento == "asce_fema":
        factor = 1.0 / _factor_B_amortiguamiento(xi_pct)
    else:
        factor = _eta_amortiguamiento(xi_pct)
    if T <= esp["Ts"]:
        return factor * esp["SDS"]
    elif T <= esp["TL"]:
        return factor * esp["SD1"] / T
    return factor * esp["SD1"] * esp["TL"] / T**2


METODOS_AMORTIGUAMIENTO = ("eurocodigo", "asce_fema")


def _validar_amortiguamiento(xi_pct: float, metodo: str) -> None:
    """#794: ξ = −5 dividía por cero y un método mal escrito aplicaba el del Eurocódigo sin decirlo."""
    if isinstance(xi_pct, bool) or not isinstance(xi_pct, (int, float)) or not 0 < xi_pct <= 100:
        raise ValueError(f"xi_pct = {xi_pct!r}: el amortiguamiento debe estar en (0, 100] % del crítico")
    if metodo not in METODOS_AMORTIGUAMIENTO:
        raise ValueError(f"metodo_amortiguamiento {metodo!r} no reconocido: use {' o '.join(METODOS_AMORTIGUAMIENTO)}")


def _periodo(p: dict, h_mm: float) -> float:
    return p["Ct"] * ((h_mm / 1000.0) ** p["alpha"])


_CAMPOS_CARGA = ("peso_propio_losa", "carga_muerta_adicional", "carga_viva_piso", "tributaria_viga", "numero_pisos")


def _validar_cargas(cargas: dict) -> None:
    """L2c-06 (#559): rechaza con el nombre del campo lo que no es un número finito y físico, nunca devuelve un número."""
    for k in _CAMPOS_CARGA:
        if k not in cargas:
            raise ValueError(f"Falta la carga '{k}'.")
        v = cargas[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ValueError(f"'{k}' debe ser un número finito; se recibió {v!r}.")
    for k in ("peso_propio_losa", "carga_muerta_adicional", "carga_viva_piso"):
        if cargas[k] < 0:
            raise ValueError(f"'{k}' no puede ser negativa ({cargas[k]!r} kN/m²).")
    if cargas["tributaria_viga"] <= 0:
        raise ValueError(f"'tributaria_viga' debe ser mayor que 0 m² ({cargas['tributaria_viga']!r}).")
    if cargas["numero_pisos"] < 1 or int(cargas["numero_pisos"]) != cargas["numero_pisos"]:
        raise ValueError(f"'numero_pisos' debe ser un entero ≥ 1 ({cargas['numero_pisos']!r}).")


def _validar_zona(zona: dict) -> None:
    """#681: R ≤ 0 daba un cortante negativo o infinito que después se veía como un nudo sin demanda."""
    for k in ("R", "Ct", "alpha"):
        v = zona[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
            raise ValueError(f"'{k}' de la zona sísmica debe ser finito y mayor que 0; se recibió {v!r}.")


def exponente_k_a432(T: float) -> float:
    """NSR-10 A.4.3.2: exponente de la distribución vertical de la fuerza sísmica según el período T (s)."""
    if not math.isfinite(T) or T <= 0:
        raise ValueError("El período T debe ser finito y positivo")
    if T <= 0.5:
        return 1.0
    return 0.75 + 0.5 * T if T <= 2.5 else 2.0


def calcular_demanda_cortante_nudo(
    cargas: dict,
    zona: dict,
    altura_piso_mm: float = 3000.0,
    xi_pct: float = 5.0,
    metodo_amortiguamiento: str = "eurocodigo",
) -> dict:
    """
    Calcula Vu de diseño combinando gravedad + sismo NSR-10 C.9.2.
    Retorna diccionario con todos los valores intermedios y finales.

    xi_pct: amortiguamiento viscoso real de la estructura en %, solo
    relevante con aislamiento sismico/disipadores. Default 5.0 =
    comportamiento NSR-10 estandar, sin cambio alguno.

    metodo_amortiguamiento: "eurocodigo" (default, issue #75, extension
    NO normativa) o "asce_fema" (issue #77, trazable a NSR-10 A.3.8.1).
    Ver docstring de _sa().
    """
    _validar_cargas(cargas)
    _validar_zona(zona)
    _validar_amortiguamiento(xi_pct, metodo_amortiguamiento)
    At    = cargas["tributaria_viga"]
    CM    = (cargas["peso_propio_losa"] + cargas["carga_muerta_adicional"]) * At * 1000
    CV    = cargas["carga_viva_piso"] * At * 1000
    n     = cargas["numero_pisos"]
    W     = (CM + CV) * n

    esp   = _espectro(zona)
    T     = _periodo(zona, altura_piso_mm * n)
    Sa    = _sa(T, esp, xi_pct, metodo_amortiguamiento)
    Vs    = (Sa / zona["R"]) * W

    # Distribución vertical A.4.3.2 (Ec. A.4.3-2/-3) con k según T (#746): k = 1 (T ≤ 0,5 s), 0,75 + 0,5·T (hasta 2,5 s),
    # 2 (T > 2,5 s). Pisos de igual masa y altura (aproximación). ΣFx = Vs para cualquier k: el cortante del nudo que se
    # devuelve es el basal, el máximo de los cortantes de piso, así que k no cambia Vu; sí cambia el reparto reportado.
    k       = exponente_k_a432(T)
    alturas = [(i + 1) * (altura_piso_mm / 1000.0) for i in range(n)]
    pesos   = [W / n] * n
    den     = sum(w * h ** k for w, h in zip(pesos, alturas))
    fuerzas = [Vs * w * h ** k / den for w, h in zip(pesos, alturas)]
    Ve      = sum(fuerzas)

    # B.2.4.2 (pág. 225): B.2.4-1 (1,4D), B.2.4-2 (1,2D + 1,6L) y B.2.4-5 (1,2D + 1,0E + 1,0L). L2c-05 (#559): faltaba 1,4D.
    Vu_14D   = 1.4 * CM
    Vu_grav  = 1.2 * CM + 1.6 * CV
    Vu_sismo = 1.2 * CM + 1.0 * Ve + 1.0 * CV
    combos   = {"1.4D": Vu_14D, "1.2D+1.6L": Vu_grav, "1.2D+1.0E+1.0L": Vu_sismo}
    gobierna = max(combos, key=combos.get)
    Vu       = combos[gobierna]

    return {
        "CM_N":          CM,
        "CV_N":          CV,
        "W_total_N":     W,
        "T_seg":         T,
        "Sa":            Sa,
        "espectro":      esp,
        "xi_pct":                xi_pct,
        "metodo_amortiguamiento": metodo_amortiguamiento,
        "eta_amortiguamiento":   _eta_amortiguamiento(xi_pct),
        "factor_B_amortiguamiento": _factor_B_amortiguamiento(xi_pct),
        "Vs_basal_N":    Vs,
        "k_distribucion": k,
        "fuerzas_piso_N": fuerzas,
        "Ve_nudo_N":     Ve,
        "Vu_14D_N":      Vu_14D,
        "Vu_gravedad_N": Vu_grav,
        "Vu_sismo_N":    Vu_sismo,
        "Vu_diseno_N":   Vu,
        "combinacion_governa": gobierna,
    }

