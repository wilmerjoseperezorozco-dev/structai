"""Edificio de cortante de varios GDL (#1241 F3): modos, participación, respuesta espectral con NSR-10 A.2.6 y
superposición modal en el tiempo.

Verificación independiente (#1245):
- modos: residuo de K·φ = ω²·M·φ, ortogonalidad ΦᵀMΦ = I y suma de masas efectivas = masa total;
- tiempo: la superposición modal (cada modo con la recurrencia exacta entre muestras) se compara con la integración
  directa del sistema acoplado por Newmark de aceleración promedio con Δt ≤ Tmín/200.
Si un residuo supera su tolerancia, el motor se abstiene.
"""
from __future__ import annotations

import math
from typing import List

import numpy as np

from .espectro import _coeficientes, sa_nsr10, subdivisiones
from .schemas import Verificacion
from .schemas_f2 import G_ESTANDAR
from .schemas_f3 import (PUNTOS_HISTORIA_MAX, Modo, PuntoHistoriaEdificio, RespuestaEspectral,
                         RespuestaEspectralModo, RespuestaTiempo, SolicitudEdificioCortante, ValorEdificioCortante)

TOL_MODOS = 1e-8
TOL_TIEMPO = 5e-3
PASOS_DIRECTA_MAX = 300_000
PERIODOS_LIBRES = 2           # tras el registro, para no perder el pico de la vibración libre
PUNTOS_POR_PERIODO_MAX = 50   # búsqueda del máximo: el pico del modo más rígido queda con error menor que 0,2 %


def matrices(masas: List[float], rigideces: List[float]):
    n = len(masas)
    M = np.diag(masas)
    K = np.zeros((n, n))
    for i in range(n):
        K[i, i] += rigideces[i]
        if i > 0:
            K[i - 1, i - 1] += rigideces[i]
            K[i - 1, i] -= rigideces[i]
            K[i, i - 1] -= rigideces[i]
    return M, K


def modos(masas, rigideces):
    M, K = matrices(masas, rigideces)
    mi = 1.0 / np.sqrt(np.diag(M))
    lam, psi = np.linalg.eigh(K * mi[:, None] * mi[None, :])
    if lam.min() <= 0:
        raise ValueError("Abstención: la matriz de rigidez no es definida positiva")
    phi = psi * mi[:, None]                                   # normalizados con la masa: ΦᵀMΦ = I
    return M, K, np.sqrt(lam), phi


def rho_cqc(w: np.ndarray, z: float) -> np.ndarray:
    """Coeficientes de correlación modal de Der Kiureghian (igual amortiguamiento en todos los modos)."""
    r = w[None, :] / w[:, None]
    return 8 * z ** 2 * (1 + r) * r ** 1.5 / ((1 - r ** 2) ** 2 + 4 * z ** 2 * r * (1 + r) ** 2)


def _historia_modal(ag: List[float], dt: float, w: float, xi: float):
    """D(t) y Ḋ(t) del modo en cada muestra del registro, exactos para excitación lineal entre muestras."""
    A, B, C, D, A1, B1, C1, D1 = _coeficientes(w, xi, dt)
    u, v = np.zeros(len(ag)), np.zeros(len(ag))
    uu = vv = 0.0
    for i in range(len(ag) - 1):
        uu, vv = A * uu + B * vv - C * ag[i] - D * ag[i + 1], A1 * uu + B1 * vv - C1 * ag[i] - D1 * ag[i + 1]
        u[i + 1], v[i + 1] = uu, vv
    return u, v


def _maximos(phi_l, w, xi, ag: List[float], dt: float, D: np.ndarray, V: np.ndarray):
    """Máximos de |u| y |deriva| por piso, buscados también entre muestras cada T/50 o menos del modo más rígido (#1357)."""
    sub = subdivisiones(dt, 2 * math.pi / float(w.max()), PUNTOS_POR_PERIODO_MAX)
    a = np.asarray(ag)
    umax = dmax = np.zeros(phi_l.shape[0])
    for j in range(1, sub + 1):
        aj = a[:-1] + (a[1:] - a[:-1]) * (j / sub)
        Q = np.empty((len(w), len(a) - 1))
        for n, wn in enumerate(w):
            c = _coeficientes(float(wn), xi, dt * j / sub)
            Q[n] = c[0] * D[n, :-1] + c[1] * V[n, :-1] - c[2] * a[:-1] - c[3] * aj
        U = phi_l @ Q
        umax = np.maximum(umax, np.max(np.abs(U), axis=1))
        dmax = np.maximum(dmax, np.max(np.abs(np.vstack([U[0], np.diff(U, axis=0)])), axis=1))
    return umax, dmax


def _maximos_libres(phi_l, w, xi, q0: np.ndarray, v0: np.ndarray):
    """Máximos de |u| y |deriva| en la vibración libre que sigue al registro (#1357, #1241), con ag = 0 desde su última muestra.

    Se recorren PERIODOS_LIBRES periodos fundamentales con paso ≤ Tmín/PUNTOS_POR_PERIODO_MAX; el amortiguamiento va reduciendo la
    amplitud. Con ξ = 0 y varios modos la suma no decae y un máximo posterior podría ser algo mayor."""
    wd = w * math.sqrt(1 - xi * xi)
    t_fin = PERIODOS_LIBRES * 2 * math.pi / float(w.min())
    n = math.ceil(t_fin * float(w.max()) / (2 * math.pi) * PUNTOS_POR_PERIODO_MAX)
    umax = dmax = np.zeros(phi_l.shape[0])
    for t in np.array_split(np.linspace(0.0, t_fin, n + 1), max(1, n // 5000)):
        fase = wd[:, None] * t[None, :]
        Q = np.exp(-xi * w[:, None] * t[None, :]) * (q0[:, None] * np.cos(fase)
                                                    + ((v0 + xi * w * q0) / wd)[:, None] * np.sin(fase))
        U = phi_l @ Q
        umax = np.maximum(umax, np.max(np.abs(U), axis=1))
        dmax = np.maximum(dmax, np.max(np.abs(np.vstack([U[0], np.diff(U, axis=0)])), axis=1))
    return umax, dmax


def _directa(M, K, C, ag: List[float], dt: float, sub: int) -> np.ndarray:
    """Newmark de aceleración promedio del sistema acoplado; devuelve u en cada muestra del registro."""
    n = M.shape[0]
    h = dt / sub
    uno = np.ones(n)
    Kh_inv = np.linalg.inv(K + 2 * C / h + 4 * M / (h * h))
    A1 = 4 * M / h + 2 * C
    u, v = np.zeros(n), np.zeros(n)
    a = np.linalg.solve(M, -M @ uno * ag[0])
    salida = np.zeros((len(ag), n))
    p_prev = -M @ uno * ag[0]
    Mu = M @ uno
    for i in range(len(ag) - 1):
        for j in range(1, sub + 1):
            g = ag[i] + (ag[i + 1] - ag[i]) * j / sub
            p = -Mu * g
            du = Kh_inv @ (p - p_prev + A1 @ v + 2 * M @ a)
            dv = 2 * du / h - 2 * v
            da = 4 * du / (h * h) - 4 * v / h - 2 * a
            u, v, a, p_prev = u + du, v + dv, a + da, p
        salida[i + 1] = u
    return salida


def edificio(s: SolicitudEdificioCortante) -> ValorEdificioCortante:
    masas, rig, xi = s.masas_kg, s.rigideces_n_m, s.razon_amortiguamiento
    n = len(masas)
    M, K, w, phi = modos(masas, rig)
    uno = np.ones(n)
    mt = float(sum(masas))
    # Verificación de los modos.
    res_eig = float(np.max(np.abs(K @ phi - M @ phi * w ** 2)) / (np.max(np.abs(K)) * np.max(np.abs(phi))))
    res_ort = float(np.max(np.abs(phi.T @ M @ phi - np.eye(n))))
    L = phi.T @ M @ uno                                        # Γ̂ (modos normalizados con la masa)
    meff = L ** 2
    res_masa = abs(float(meff.sum()) - mt) / mt
    residuo = max(res_eig, res_ort, res_masa)
    if residuo > TOL_MODOS:
        raise ValueError(f"Abstención: los modos no cumplen K·φ = ω²·M·φ, la ortogonalidad o la suma de masas "
                         f"(residuo {residuo:g})")
    lista = []
    for j in range(n):
        forma = phi[:, j] / phi[-1, j]
        gam = float((forma @ M @ uno) / (forma @ M @ forma))
        lista.append(Modo(numero=j + 1, periodo_s=2 * math.pi / w[j], frecuencia_rad_s=float(w[j]),
                          forma=[float(x) for x in forma], factor_participacion=gam, masa_efectiva_kg=float(meff[j]),
                          fraccion_masa=float(meff[j] / mt)))
    acum = np.cumsum(meff) / mt
    n90 = int(np.argmax(acum >= 0.90 - 1e-12) + 1)
    pasos = [f"M = diag(mᵢ), K tridiagonal con kᵢ + kᵢ₊₁ en la diagonal; {n} pisos, masa total {mt:.6g} kg",
             "Modos: K·φ = ω²·M·φ resuelto como M^(−1/2)·K·M^(−1/2) simétrica; Γn = φnᵀM1/φnᵀMφn; "
             "M̄n = (φnᵀM1)²/φnᵀMφn",
             "Periodos: " + ", ".join(f"T{j + 1} = {2 * math.pi / w[j]:.4g} s" for j in range(min(n, 5)))
             + ("…" if n > 5 else ""),
             f"Modos para M̄ ≥ 0,90·M: {n90} (A.5.4-1/2)"]
    esp = None
    if s.nsr10 is not None:
        sa = np.array([sa_nsr10(2 * math.pi / wj, s.nsr10) for wj in w])
        sd = sa * G_ESTANDAR / w ** 2
        U = phi * (L * sd)[None, :]                            # columna j: desplazamientos del modo j
        V = meff * sa * G_ESTANDAR
        rho = rho_cqc(w, xi)
        u_srss = np.sqrt((U ** 2).sum(axis=1))
        u_cqc = np.sqrt(np.maximum(np.einsum("ij,jk,ik->i", U, rho, U), 0))
        esp = RespuestaEspectral(
            por_modo=[RespuestaEspectralModo(numero=j + 1, sa_g=float(sa[j]), desplazamiento_techo_m=float(U[-1, j]),
                                             cortante_basal_n=float(V[j])) for j in range(n)],
            desplazamientos_srss_m=[float(x) for x in u_srss], desplazamientos_cqc_m=[float(x) for x in u_cqc],
            cortante_basal_srss_n=float(np.sqrt((V ** 2).sum())), cortante_basal_cqc_n=float(np.sqrt(max(V @ rho @ V, 0))),
            modos_para_90_por_ciento=n90)
        pasos.append("Espectral: Sdn = Sa(Tn)·g/ωn²; un = φn·Γn·Sdn; Vbn = M̄n·Sa(Tn)·g; combinación SRSS y CQC "
                     f"(ξ = {xi:g}); Vb CQC = {esp.cortante_basal_cqc_n:.6g} N")
    tiempo = None
    res_t = 0.0
    pasos_dir = 0
    if s.acelerograma is not None:
        ag = s.acelerograma.en_m_s2()
        dt = s.acelerograma.paso_s
        hist = [_historia_modal(ag, dt, float(wj), xi) for wj in w]
        Q, Qv = np.array([h[0] for h in hist]), np.array([h[1] for h in hist])   # D_n(t) y su derivada, modo × muestra
        Umod = (phi * L[None, :]) @ Q                                            # piso × muestra
        tmin = 2 * math.pi / float(w.max())
        sub = max(1, math.ceil(dt / (tmin / 200)))
        pasos_dir = sub * (len(ag) - 1)
        if pasos_dir > PASOS_DIRECTA_MAX:
            raise ValueError(f"La verificación por integración directa necesita {pasos_dir} pasos (> {PASOS_DIRECTA_MAX}): "
                             "acorte el registro o revise el modo más rígido")
        Cm = M @ phi @ np.diag(2 * xi * w) @ phi.T @ M
        Udir = _directa(M, K, Cm, ag, dt, sub).T
        escala = float(np.max(np.abs(Umod[-1]))) or 1e-300
        res_t = float(np.max(np.abs(Umod[-1] - Udir[-1]))) / escala
        if res_t > TOL_TIEMPO:
            raise ValueError(f"Abstención: la superposición modal no coincide con la integración directa del sistema "
                             f"acoplado (diferencia relativa {res_t:g}, tolerancia {TOL_TIEMPO:g})")
        vb = rig[0] * Umod[0]
        paso_h = max(1, math.ceil(len(ag) / PUNTOS_HISTORIA_MAX))
        idx = list(range(0, len(ag), paso_h))
        umax, dmax = _maximos(phi * L[None, :], w, xi, ag, dt, Q, Qv)
        ulib, dlib = _maximos_libres(phi * L[None, :], w, xi, Q[:, -1], Qv[:, -1])
        umax, dmax = np.maximum(umax, ulib), np.maximum(dmax, dlib)
        tiempo = RespuestaTiempo(
            historia=[PuntoHistoriaEdificio(t_s=i * dt, desplazamiento_techo_m=float(Umod[-1, i]),
                                            cortante_basal_n=float(vb[i])) for i in idx],
            desplazamiento_max_m=[float(x) for x in umax],
            deriva_max_m=[float(x) for x in dmax],
            deriva_relativa_max=([float(d / h) for d, h in zip(dmax, s.alturas_entrepiso_m)]
                                 if s.alturas_entrepiso_m else None),
            cortante_basal_max_n=float(rig[0] * dmax[0]), error_integracion_directa=res_t)
        pasos.append(f"Tiempo: q̈n + 2ξωn·q̇n + ωn²·qn = −Γn·ag, exacto entre muestras; u = Σ φn·qn; Vb = k1·u1; "
                     "los máximos se buscan también entre muestras "
                     f"y en {PERIODOS_LIBRES} periodos fundamentales de vibración libre tras el registro "
                     f"(máximo {tiempo.cortante_basal_max_n:.6g} N)")
    pasos.append(f"Verificación: modos (residuo {residuo:.2g})"
                 + (f"; superposición modal contra Newmark acoplado con {pasos_dir} pasos (diferencia {res_t:.2g})"
                    if tiempo else ""))
    return ValorEdificioCortante(
        modos=lista, masa_total_kg=mt, suma_fraccion_masa=float(acum[-1]), espectral=esp, tiempo=tiempo,
        verificacion=Verificacion(metodo="K·φ = ω²·M·φ, ΦᵀMΦ = I y ΣM̄ = M; en el tiempo, Newmark de aceleración "
                                         "promedio del sistema acoplado con Δt ≤ Tmín/200",
                                  residuo_max=max(residuo, res_t), tolerancia=TOL_TIEMPO if tiempo else TOL_MODOS,
                                  pasos_integracion=pasos_dir),
        pasos=pasos)
