"""Golpe de ariete por el método de las características (MOC), tubería simple con embalse aguas arriba y válvula aguas abajo.

Ecuaciones (Wylie y Streeter; Chaudhry), con B = a/(g·A) y R = f·Δx/(2g·D·A²):
    C+:  H_P = C_P − B_P·Q_P,   C_P = H_{i−1} + B·Q_{i−1},   B_P = B + R·|Q_{i−1}|
    C−:  H_P = C_M + B_M·Q_P,   C_M = H_{i+1} − B·Q_{i+1},   B_M = B + R·|Q_{i+1}|
Malla con Courant = 1 (Δt = Δx/a). Fricción de Darcy-Weisbach cuasi-permanente, integrada en el tramo como R·Q_P·|Q_A| (estable).
Válvula: Q_P = τ(t)·Q0·√(H_P/H0v), cierre lineal τ = 1 − t/Tc. No se modela separación de columna: ante cavitación se avisa y los
resultados posteriores a ella dejan de ser válidos."""
import math
from typing import Any, Dict

import numpy as np

from .gradiente import _finito

_G = 9.80665
_K_AGUA_PA = 2.07e9
_RHO_AGUA = 1000.0
_P_ATM_PA = 101325.0
_P_VAPOR_PA = 2339.0                                  # agua a 20 °C
H_VAPOR_M = -(_P_ATM_PA - _P_VAPOR_PA) / (_RHO_AGUA * _G)     # carga manométrica de vapor al nivel del mar, ≈ −10,09 m
_MAX_TRAMOS = 2000
_MAX_PASOS_TIEMPO = 200_000
_MAX_OPERACIONES = 20_000_000
_MAX_PUNTOS_SERIE = 2000


def coeficiente_anclaje(poisson: float, anclaje: str) -> float:
    """c1 de la fórmula de celeridad (Wylie y Streeter): «todo» anclada en todo su largo, 1 − ν²; «aguas_arriba» anclada solo
    en el extremo aguas arriba, 1 − ν/2; «dilatacion» con juntas de dilatación en todo su largo, 1."""
    if not (0.0 < _finito(poisson, "poisson") < 0.5):
        raise ValueError("la relación de Poisson debe estar entre 0 y 0,5")
    if anclaje == "todo":
        return 1.0 - poisson ** 2
    if anclaje == "aguas_arriba":
        return 1.0 - poisson / 2.0
    if anclaje == "dilatacion":
        return 1.0
    raise ValueError("anclaje debe ser «todo», «aguas_arriba» o «dilatacion»")


def celeridad_korteweg(diametro_m: float, espesor_m: float, e_tuberia_pa: float, k_fluido_pa: float = _K_AGUA_PA,
                       rho: float = _RHO_AGUA, c1: float = 1.0) -> float:
    """a = √(K/ρ)/√(1 + c1·K·D/(E·e)), sin aire disuelto; c1 = 1 es tubería de pared delgada con juntas de dilatación."""
    for nombre, v in (("diametro_m", diametro_m), ("espesor_m", espesor_m), ("e_tuberia_pa", e_tuberia_pa),
                      ("k_fluido_pa", k_fluido_pa), ("rho", rho), ("c1", c1)):
        if _finito(v, nombre) <= 0:
            raise ValueError(f"{nombre} debe ser positivo")
    return math.sqrt(k_fluido_pa / rho) / math.sqrt(1.0 + c1 * k_fluido_pa * diametro_m / (e_tuberia_pa * espesor_m))


def h_vapor_por_altitud(altitud_m: float, p_vapor_pa: float = _P_VAPOR_PA) -> float:
    """Carga manométrica de vapor a una altitud, con la atmósfera estándar: P = 101325·(1 − 2,25577e-5·h)^5,25588."""
    if not (-500.0 <= _finito(altitud_m, "altitud_m") <= 6000.0):
        raise ValueError("altitud_m debe estar entre −500 y 6000 m")
    p_atm = _P_ATM_PA * (1.0 - 2.25577e-5 * altitud_m) ** 5.25588
    return -(p_atm - p_vapor_pa) / (_RHO_AGUA * _G)


def simular_ariete(*, longitud_m: float, diametro_m: float, celeridad_ms: float, f_darcy: float, caudal_m3s: float,
                   carga_embalse_m: float, t_cierre_s: float, t_fin_s: float, n_tramos: int = 50,
                   h_vapor_m: float = H_VAPOR_M, detener_en_cavitacion: bool = True) -> Dict[str, Any]:
    """Cierre lineal de una válvula en el extremo aguas abajo. Cargas manométricas sobre el eje de la tubería (horizontal)."""
    for nombre, v in (("longitud_m", longitud_m), ("diametro_m", diametro_m), ("celeridad_ms", celeridad_ms),
                      ("caudal_m3s", caudal_m3s), ("t_fin_s", t_fin_s)):
        if _finito(v, nombre) <= 0:
            raise ValueError(f"{nombre} debe ser positivo")
    if _finito(f_darcy, "f_darcy") < 0:
        raise ValueError("f_darcy no puede ser negativo")
    if _finito(t_cierre_s, "t_cierre_s") < 0:
        raise ValueError("t_cierre_s no puede ser negativo")
    _finito(carga_embalse_m, "carga_embalse_m")
    _finito(h_vapor_m, "h_vapor_m")
    if isinstance(n_tramos, bool) or not isinstance(n_tramos, int) or not (2 <= n_tramos <= _MAX_TRAMOS):
        raise ValueError(f"n_tramos debe ser un entero entre 2 y {_MAX_TRAMOS}")

    longitud_m, diametro_m, celeridad_ms = float(longitud_m), float(diametro_m), float(celeridad_ms)
    caudal_m3s, carga_embalse_m, t_cierre_s, t_fin_s, f_darcy = float(caudal_m3s), float(carga_embalse_m), float(t_cierre_s), float(t_fin_s), float(f_darcy)
    n = n_tramos
    dx = longitud_m / n
    dt = dx / celeridad_ms
    pasos = int(math.floor(t_fin_s / dt + 1e-9))                # #795: ni un paso más allá del horizonte pedido
    if pasos < 1:
        raise ValueError(f"t_fin_s = {t_fin_s:g} s es menor que un paso de tiempo ({dt:.4g} s): aumente t_fin_s o n_tramos")
    if pasos > _MAX_PASOS_TIEMPO or pasos * (n + 1) > _MAX_OPERACIONES:
        raise ValueError(f"la simulación pide {pasos} pasos de tiempo con {n} tramos: reduzca t_fin_s o n_tramos "
                         f"(máximo {_MAX_PASOS_TIEMPO} pasos)")
    area = math.pi * diametro_m ** 2 / 4.0
    v0 = caudal_m3s / area
    b = celeridad_ms / (_G * area)
    r = f_darcy * dx / (2.0 * _G * diametro_m * area ** 2)
    perdida_total = r * n * caudal_m3s ** 2
    h0_valvula = carga_embalse_m - perdida_total
    if h0_valvula <= 0:
        raise ValueError(f"la carga del embalse ({carga_embalse_m:g} m) no alcanza para el caudal pedido: la pérdida por fricción "
                         f"({perdida_total:.2f} m) deja una carga en la válvula de {h0_valvula:.2f} m ≤ 0")
    cv = caudal_m3s ** 2 / h0_valvula          # Q² = Cv·H a apertura total

    h = carga_embalse_m - r * caudal_m3s ** 2 * np.arange(n + 1)
    q = np.full(n + 1, caudal_m3s, dtype=float)
    h_max, h_min = h.copy(), h.copy()
    paso_salida = max(1, int(math.ceil(pasos / _MAX_PUNTOS_SERIE)))
    tiempos, serie_h, serie_q = [0.0], [float(h[-1])], [float(q[-1])]
    cav = None                    # #968: primer instante y sección donde la carga llega a la de vapor

    for k in range(1, pasos + 1):
        t = k * dt
        tau = max(0.0, 1.0 - t / t_cierre_s) if t_cierre_s > 0 else 0.0
        # Fricción semiimplícita r·Q_P·|Q_A| (#1357): con r·Q|Q| explícita el pico quedaba hasta 7 % corto en líneas largas y
        # delgadas (50 tramos) y el cálculo divergía cuando la pérdida por tramo se acerca a la sobrepresión de Joukowsky.
        cp = h[:-1] + b * q[:-1]                                        # llega por C+ a los nodos 1..n: H = cp − bp·Q
        cm = h[1:] - b * q[1:]                                          # llega por C− a los nodos 0..n−1: H = cm + bm·Q
        bp, bm = b + r * np.abs(q[:-1]), b + r * np.abs(q[1:])
        h_n, q_n = np.empty_like(h), np.empty_like(q)
        q_n[1:-1] = (cp[:-1] - cm[1:]) / (bp[:-1] + bm[1:])
        h_n[1:-1] = cp[:-1] - bp[:-1] * q_n[1:-1]
        h_n[0] = carga_embalse_m                                        # embalse de nivel constante
        q_n[0] = (carga_embalse_m - cm[0]) / bm[0]
        c_v = tau * tau * cv                                            # válvula: Q² = (τ²·Cv)·H
        q_n[-1] = 0.5 * (-bp[-1] * c_v + math.sqrt((bp[-1] * c_v) ** 2 + 4.0 * c_v * max(cp[-1], 0.0))) if c_v > 0 else 0.0
        h_n[-1] = cp[-1] - bp[-1] * q_n[-1]
        h, q = h_n, q_n
        if not (math.isfinite(float(h[-1])) and math.isfinite(float(q[-1]))):
            raise ValueError("el cálculo del transitorio divergió (resultado no finito)")
        bajo = h < h_vapor_m
        if cav is None and bajo.any() and not detener_en_cavitacion:
            cav = {"t_s": t, "x_m": float(int(np.argmax(bajo)) * dx)}    # solo verificación numérica del esquema
        if detener_en_cavitacion and bajo.any():
            # #968: al llegar a la presión de vapor se forma una cavidad (separación de columna) y el modelo monofásico deja
            # de representar el flujo; su colapso puede dar un pico mayor. Se detiene aquí: la envolvente vale hasta t_cav.
            i = int(np.argmax(bajo))
            cav = {"t_s": t, "x_m": float(i * dx)}
            np.maximum(h_max, h, out=h_max)
            np.minimum(h_min, np.maximum(h, h_vapor_m), out=h_min)
            tiempos.append(t)
            serie_h.append(float(max(h[-1], h_vapor_m)))
            serie_q.append(float(q[-1]))
            break
        np.maximum(h_max, h, out=h_max)
        np.minimum(h_min, h, out=h_min)
        if k % paso_salida == 0 or k == pasos:
            tiempos.append(t)
            serie_h.append(float(h[-1]))
            serie_q.append(float(q[-1]))

    t_critico = 2.0 * longitud_m / celeridad_ms
    return {
        "joukowsky_m": celeridad_ms * v0 / _G,
        "velocidad_inicial_ms": v0,
        "carga_valvula_inicial_m": h0_valvula,
        "tiempo_critico_s": t_critico,
        "periodo_s": 2.0 * t_critico,
        "cierre": "rápido" if t_cierre_s < t_critico else "lento",
        "paso_tiempo_s": dt,
        "valvula": {"h_max_m": float(h_max[-1]), "h_min_m": float(h_min[-1]), "carga_m": serie_h, "caudal_m3s": serie_q},
        "envolvente": {"x_m": [float(i * dx) for i in range(n + 1)], "h_max_m": [float(v) for v in h_max],
                       "h_min_m": [float(v) for v in h_min]},
        "tiempos_s": tiempos,
        "h_vapor_m": float(h_vapor_m),
        "cavitacion": cav is not None,
        "primera_cavitacion": cav,                 # {t_s, x_m} o None (#968)
        "envolvente_valida_hasta_s": cav["t_s"] if cav else float(tiempos[-1]),
    }
