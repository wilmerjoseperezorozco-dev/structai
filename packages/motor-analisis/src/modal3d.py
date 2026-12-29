"""Análisis modal y dinámico elástico espectral de edificios 3D con diafragma rígido (#274, F2).

Numerales leídos en el corpus `nsr10_chunks` (2026-11-19):
  A.5.2.1.1  modelo 3D con diafragma rígido: la masa de cada diafragma se concentra en su centro de masa
             (ux, uy y giro rz con la inercia rotacional de la planta).
  A.5.3.2    espectro de diseño de A.2.6 (lo entrega el llamador: motor-geopot).
  A.5.4-1/2  M̄j = Σ M̄mj ≥ 0,90·M en cada dirección;  M̄mj = (Σ mi·φij)² / Σ mi·φij².
  A.5.4-3    Vmj = Sam·g·M̄mj.
  A.5.4.4    combinación estadística de las respuestas modales máximas (CQC; SRSS si no hay interacción modal).
  A.5.4.5    Vtj ≥ 0,80·Vs (regular) o 0,90·Vs (irregular); si no, todos los resultados se multiplican por
             0,80·Vs/Vtj o 0,90·Vs/Vtj (A.5.4-4/-5). Si Vtj ya es mayor, no se reduce.
  A.3.6.7    en el análisis dinámico la torsión accidental queda a opción del diseñador: aquí se modela, si se pide,
             corriendo el centro de masa ±5 % de la dimensión perpendicular (cuatro modelos adicionales).
Las masas se condensan estáticamente sobre los grados de libertad de los maestros (exacto con masas solo en ellos).
Las derivas se combinan modo a modo (la deriva de cada modo se combina, no la diferencia de desplazamientos
combinados), como pide A.5.4.1 (c).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

import numpy as np
from scipy.linalg import eigh

from .portico3d import Diafragma, Portico3D
from .sismo3d import (EXCENTRICIDAD_ACCIDENTAL, FACTOR_FISURADA, LIMITE_DERIVA, Q_INESTABLE, Q_PDELTA, Piso,
                      _ejes, _estado_p_delta, exigir_pesos_coherentes, factor_p_delta, indice_estabilidad)

G = 9.8                      # m/s², A.5.0
AMORTIGUAMIENTO = 0.05       # el espectro de A.2.6 es para 5 % del crítico
MASA_MIN = 0.90
AJUSTE = {"regular": 0.80, "irregular": 0.90}


@dataclass(frozen=True)
class Modos:
    periodos: np.ndarray        # (p,) s
    omega: np.ndarray           # (p,) rad/s
    phi: np.ndarray             # (3n, p) normalizados a la masa, orden [ux, uy, rz] por piso
    gamma: np.ndarray           # (p, 2) factores de participación en X e Y
    masa_efectiva: np.ndarray   # (p, 2) M̄mj
    masa_total: float


def masas_piso(pisos: list[Piso]) -> list[tuple[float, float]]:
    """(m, Jm) por piso: m = peso sísmico/g; inercia rotacional de una planta rectangular uniforme m·(a² + b²)/12.
    Nunca toma carga_vertical_kn: esa es Pi, de P-Delta (#1234)."""
    for p in pisos:
        if p.peso_sismico_kn is None:
            raise ValueError(f"Piso {p.diafragma}: falta peso_sismico_kn, el peso de la masa sísmica (NSR-10 A.5.2.2). No se "
                             "toma de carga_vertical_kn, que es la muerta + viva de P-Delta (A.6.2-2)")
        exigir_pesos_coherentes(p)
    return [(p.peso_sismico_kn / G, p.peso_sismico_kn / G * (p.dim_x_m**2 + p.dim_y_m**2) / 12.0) for p in pisos]


def modos(modelo: Portico3D, masas: list[tuple[float, float]]) -> Modos:
    if len(masas) != len(modelo.diafragmas):
        raise ValueError("Debe haber una masa por diafragma (A.5.2.1.1)")
    if any(m <= 0 or j <= 0 for m, j in masas):
        raise ValueError("Las masas y las inercias rotacionales deben ser positivas")
    idx = [g for d in modelo.diafragmas for g in modelo._maestro_idx[d.nombre]]
    otros = np.setdiff1d(np.arange(modelo._nred), idx)
    K = modelo._Kr
    Kmm = K[np.ix_(idx, idx)]
    if otros.size:
        Kms = K[np.ix_(idx, otros)]
        Kmm = Kmm - Kms @ np.linalg.solve(K[np.ix_(otros, otros)], Kms.T)
    Kc = 0.5 * (Kmm + Kmm.T)
    M = np.diag([v for m, j in masas for v in (m, m, j)])
    w2, phi = eigh(Kc, M)
    if np.any(w2 <= 0):
        raise ValueError("Modo con frecuencia no positiva: el modelo lateral es inestable")
    omega = np.sqrt(w2)
    n = len(masas)
    r = np.zeros((3 * n, 2))
    r[0::3, 0] = 1.0
    r[1::3, 1] = 1.0
    gamma = phi.T @ M @ r
    return Modos(2 * math.pi / omega, omega, phi, gamma, gamma**2, float(sum(m for m, _ in masas)))


def cqc(valores: np.ndarray, omega: np.ndarray, z: float = AMORTIGUAMIENTO) -> np.ndarray:
    """Combinación cuadrática completa (Der Kiureghian) sobre el eje 0 (modos)."""
    r = omega[None, :] / omega[:, None]
    rho = 8 * z**2 * (1 + r) * r**1.5 / ((1 - r**2) ** 2 + 4 * z**2 * r * (1 + r) ** 2)
    v = np.asarray(valores, float)
    if v.ndim == 1:
        return float(np.sqrt(max(v @ rho @ v, 0.0)))
    return np.sqrt(np.maximum(np.einsum("i...,ij,j...->...", v, rho, v), 0.0))


def _respuestas(modelo: Portico3D, pisos: list[Piso], md: Modos, sa: Callable[[float], float], j: int, pares):
    """Respuestas modales (p, ...) en la dirección de excitación j: desplazamientos de maestros, cortantes y derivas."""
    n = len(pisos)
    sa_m = np.array([sa(T) for T in md.periodos], float)
    if not (np.all(np.isfinite(sa_m)) and np.all(sa_m >= 0)):     # #1642: un Sa negativo desaparece al elevarlo al cuadrado
        raise ValueError("El espectro debe dar Sa finita y no negativa en todos los periodos del modelo (A.2.6)")
    A = md.gamma[:, j] * sa_m * G / md.omega**2           # amplitud modal
    U = md.phi * A[None, :]                               # (3n, p)
    ux, uy, th = U[0::3].T, U[1::3].T, U[2::3].T          # (p, n)
    masas = masas_piso(pisos)
    fuerzas = np.array([[masas[i][0] * md.omega[m] ** 2 * (ux if j == 0 else uy)[m, i] for i in range(n)]
                        for m in range(len(md.omega))])     # fuerzas inerciales en la dirección j
    cort = np.cumsum(fuerzas[:, ::-1], axis=1)[:, ::-1]   # cortante de piso por modo
    dcm = np.diff(np.concatenate([np.zeros((len(md.omega), 1)), ux if j == 0 else uy], axis=1), axis=1)
    puntos = []                                           # por piso: (p, k, 2) derivas de punto (x, y)
    for i, p in enumerate(pisos):
        d = next(dd for dd in modelo.diafragmas if dd.nombre == p.diafragma)
        filas = []
        for k in pares[i]:
            xk, yk = modelo.nodos[k].x - d.x_cm, modelo.nodos[k].y - d.y_cm
            sup = np.stack([ux[:, i] - yk * th[:, i], uy[:, i] + xk * th[:, i]], axis=1)
            if i > 0:
                db = next(dd for dd in modelo.diafragmas if dd.nombre == pisos[i - 1].diafragma)
                xb, yb = modelo.nodos[k].x - db.x_cm, modelo.nodos[k].y - db.y_cm
                inf = np.stack([ux[:, i - 1] - yb * th[:, i - 1], uy[:, i - 1] + xb * th[:, i - 1]], axis=1)
            else:
                inf = 0.0
            filas.append(sup - inf)
        puntos.append(np.stack(filas, axis=1))
    vbase = sa_m * G * md.masa_efectiva[:, j]             # A.5.4-3
    return {"vbase": vbase, "cortante": cort, "deriva_cm": dcm, "puntos": puntos, "sa": sa_m}


def _con_cm_corrido(modelo: Portico3D, pisos: list[Piso], dx: float, dy: float) -> Portico3D:
    nuevos = [Diafragma(d.nombre, d.nodos, d.x_cm + dx * p.dim_x_m, d.y_cm + dy * p.dim_y_m)
              for d, p in zip(modelo.diafragmas, pisos)]
    return Portico3D(modelo.nodos, modelo.elementos, modelo.apoyos, nuevos, modelo.membranas)


def combinar_variantes_piso(P_i: float, h_m: float, casos: list[tuple[str, float, float, float]]) -> dict:
    """#786: índice de estabilidad de un piso con varias variantes torsionales. `casos`: (nombre, Δcm, V, Δpunto) de la MISMA
    respuesta. Qi = P·Δcm/(V·h) (A.6.2-2) se forma dentro de cada caso y gobierna el máximo; δpd = Δcm·Qi/(1−Qi) (A.6.2-3) se
    suma al Δ del mismo caso antes de la envolvente (A.6.2-4). Nunca se divide el máximo Δcm de un caso por el máximo V de otro."""
    filas = []
    for nombre, cm, v, pt in casos:
        q = indice_estabilidad(P_i, cm, v, h_m)
        pd = cm * q / (1.0 - q) if Q_PDELTA < q <= Q_INESTABLE else 0.0
        filas.append({"caso": nombre, "Qi": float(q), "cm": float(cm), "v": float(v), "pt": float(pt), "pd": float(pd)})
    gob = max(filas, key=lambda c: c["Qi"])
    Q = gob["Qi"]
    return {"deriva_cm_m": max(c["cm"] + c["pd"] for c in filas), "deriva_punto_m": max(c["pt"] + c["pd"] for c in filas),
            "cortante_kn": max(c["v"] for c in filas), "Qi": Q, "deriva_p_delta_m": gob["pd"],
            "caso_Qi": gob["caso"], "deriva_cm_caso_Qi_m": gob["cm"], "cortante_caso_Qi_kn": gob["v"],
            "carga_vertical_acumulada_kn": float(P_i), "altura_entrepiso_m": float(h_m),
            "factor_fuerzas_p_delta": factor_p_delta(Q),
            "p_delta": "inestable" if Q > Q_INESTABLE else ("incluido" if Q > Q_PDELTA else "no")}


def espectral(modelo: Portico3D, pisos: list[Piso], sa: Callable[[float], float], vs: tuple[float, float],
              regularidad: str, sistema: str, secciones_fisuradas: bool, torsion_accidental: bool = False) -> dict:
    """Análisis dinámico elástico espectral (A.5.4) con ajuste A.5.4.5 y derivas A.6."""
    if regularidad not in AJUSTE:
        raise ValueError(f"Regularidad '{regularidad}' no reconocida; válidas: {', '.join(AJUSTE)}")
    if sistema not in LIMITE_DERIVA:
        raise ValueError(f"Sistema '{sistema}' no reconocido (Tabla A.6.4-1)")
    if len(vs) != 2 or not all(math.isfinite(v) and v > 0 for v in vs):    # #1642: con NaN o negativo el ajuste quedaba en 1
        raise ValueError("El cortante estático Vs (A.4.3) debe ser finito y mayor que cero en las dos direcciones: con él se ajusta el espectral (A.5.4.5)")
    if [p.diafragma for p in pisos] != [d.nombre for d in modelo.diafragmas]:
        raise ValueError("Los pisos deben darse de abajo hacia arriba, uno por diafragma y en el mismo orden")
    pares = _ejes(modelo, pisos)
    masas = masas_piso(pisos)
    variantes = [("centro", modelo)]
    if torsion_accidental:
        e = EXCENTRICIDAD_ACCIDENTAL
        variantes += [(f"cm{nm}", _con_cm_corrido(modelo, pisos, dx, dy))
                      for nm, dx, dy in (("+x", e, 0), ("-x", -e, 0), ("+y", 0, e), ("-y", 0, -e))]
    md0 = modos(modelo, masas)
    frac = md0.masa_efectiva.sum(axis=0) / md0.masa_total
    if np.any(frac < MASA_MIN - 1e-9):
        raise ValueError("Los modos no alcanzan el 90 % de la masa (A.5.4.2)")
    n = len(pisos)
    limite = LIMITE_DERIVA[sistema]
    fis = FACTOR_FISURADA if secciones_fisuradas else 1.0
    P = np.cumsum([p.carga_vertical_kn for p in pisos][::-1])[::-1]
    out_dir = {}
    for j, nombre in ((0, "x"), (1, "y")):
        vt = cqc(_respuestas(modelo, pisos, md0, sa, j, pares)["vbase"], md0.omega)
        if vt <= 0:
            raise ValueError("El espectro da cortante dinámico cero: no hay nada que ajustar a Vs (A.5.4.5). Revise Sa")
        factor = max(1.0, AJUSTE[regularidad] * vs[j] / vt)
        # #786: Qi = P·Δcm/(V·h) se forma DENTRO de cada variante torsional (mismo Δcm y mismo V); luego se toma el máximo
        # de Qi con el caso que gobierna. Antes se dividía el máximo Δcm de una variante por el máximo V de otra.
        por_variante = []
        for nom_v, mod in variantes:
            md = md0 if mod is modelo else modos(mod, masas)
            r = _respuestas(mod, pisos, md, sa, j, _ejes(mod, pisos))
            cm = factor * cqc(r["deriva_cm"], md.omega)
            v = factor * cqc(r["cortante"], md.omega)
            pt = np.array([factor * np.max(np.hypot(*cqc(r["puntos"][i], md.omega).T)) for i in range(n)])
            por_variante.append((nom_v, cm, v, pt))
        filas = []
        for i, p in enumerate(pisos):
            fila = combinar_variantes_piso(float(P[i]), p.altura_entrepiso_m,
                                           [(nom_v, cm[i], v[i], pt[i]) for nom_v, cm, v, pt in por_variante])
            h = p.altura_entrepiso_m
            fila.update({"piso": p.diafragma,
                         "uso_limite_cm": float(fis * fila["deriva_cm_m"] / h / limite),
                         "uso_limite_punto": float(fis * fila["deriva_punto_m"] / h / limite)})
            filas.append(fila)
        out_dir[nombre] = {"Vt_sin_ajuste_kn": float(vt), "Vs_kn": float(vs[j]), "razon_Vt_Vs": float(vt / vs[j]),
                           "factor_ajuste": float(factor), "pisos": filas}
    return {"periodos_s": md0.periodos.tolist(),
            "masa_participante": {"x": float(frac[0]), "y": float(frac[1])},
            "masa_efectiva_modal": md0.masa_efectiva.tolist(), "direcciones": out_dir,
            "torsion_accidental": torsion_accidental, "limite_deriva": limite, "factor_fisuradas": fis,
            "uso_max_punto": max(f["uso_limite_punto"] for d in out_dir.values() for f in d["pisos"]),
            "uso_max_cm": max(f["uso_limite_cm"] for d in out_dir.values() for f in d["pisos"]),
            "Qi_max": max(f["Qi"] for d in out_dir.values() for f in d["pisos"]),
            "estado_p_delta": _estado_p_delta([f for d in out_dir.values() for f in d["pisos"]])}
