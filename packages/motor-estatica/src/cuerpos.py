"""Equilibrio de cuerpos rígidos planos unidos por rótulas (#1238 F1).

Cada cuerpo rígido aporta 3 ecuaciones (ΣFx = 0, ΣFy = 0, ΣM = 0). Las incógnitas son las reacciones de los apoyos
y las dos componentes de la fuerza en cada rótula interna. El rango de la matriz de equilibrio decide:
- rango < ecuaciones → mecanismo o geometría inestable (reacciones concurrentes o paralelas): no hay solución estática.
- rango = ecuaciones < incógnitas → hiperestática de grado incógnitas − ecuaciones: la estática sola no la resuelve.
- rango = ecuaciones = incógnitas → isostática: solución única.

Los diagramas N, V, M salen por el método de las secciones: en cada corte se suman las fuerzas que actúan sobre el
tramo entre el primer punto del cuerpo y el corte, cargas distribuidas incluidas por integración exacta (Simpson es
exacto para el integrando de grado 2 de una carga lineal en un tramo recto).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .schemas import (Abstencion, Determinacion, DiagramaCuerpo, FuerzaRotula, PuntoDiagrama, Reaccion,
                      SolicitudCuerpos, ValorCuerpos)
from contrato_motor.equilibrio import equilibrio_2d  # noqa: E402  (schemas pone contrato-motor en sys.path)

TOL_RANGO = 1e-9          # valor singular relativo bajo el cual una dirección se considera sin restricción
TOL_RESIDUO = 1e-6        # misma tolerancia que contrato_motor.equilibrio
SENSIBILIDAD_AVISO = 1e3   # criterio de ingeniería: una carga unitaria puede dar fuerzas 1000 veces mayores


def sensibilidad(A: np.ndarray, filas_momento=(), l_ref: float = 1.0) -> float:
    """Mayor fuerza que una carga unitaria puede producir en una isostática: máx |A⁻¹| con la matriz adimensional (#1321).

    `l_ref`: factor que lleva las filas de momento a M/L, con L el tamaño real del conjunto. Las incógnitas que son momentos
    (columnas sin fuerza) también se expresan como M/L. Así no depende de las unidades ni de la escala. El rango separa lo
    estable del mecanismo; esto mide lo cerca que está un conjunto estable de serlo: crece como 1/(distancia al mecanismo)."""
    M = A.copy()
    filas_momento = list(filas_momento)
    if filas_momento:
        M[filas_momento, :] *= l_ref
        fuerza = np.setdiff1d(np.arange(M.shape[0]), filas_momento)
        for j in range(M.shape[1]):
            if not np.any(M[fuerza, j]):
                M[:, j] /= np.abs(M[:, j]).max()
    return float(np.abs(np.linalg.inv(M)).max())


def aviso_sensibilidad(kappa: float) -> list[str]:
    if kappa <= SENSIBILIDAD_AVISO:
        return []
    return [f"Geometría casi inestable: una carga puede producir fuerzas hasta {kappa:.2g} veces mayores, y un error pequeño "
            "en la posición o el ángulo de un apoyo cambia mucho el resultado. Reubique los apoyos o las barras; no diseñe "
            "con estas fuerzas."]


def _u(grados: float) -> np.ndarray:
    a = math.radians(grados)
    return np.array([math.cos(a), math.sin(a)])


def _cruz(a: np.ndarray, b: np.ndarray) -> float:
    return float(a[0] * b[1] - a[1] * b[0])


class _Eje:
    """Polilínea del cuerpo con su parámetro de longitud de arco."""

    def __init__(self, puntos):
        self.p = np.array([[q.x, q.y] for q in puntos], dtype=float)
        tramos = np.diff(self.p, axis=0)
        self.l = np.hypot(tramos[:, 0], tramos[:, 1])
        if np.any(self.l <= 0):
            raise ValueError("Un cuerpo tiene dos puntos consecutivos repetidos (tramo de longitud nula)")
        self.t = tramos / self.l[:, None]
        self.n = np.stack([-self.t[:, 1], self.t[:, 0]], axis=1)
        self.s0 = np.concatenate([[0.0], np.cumsum(self.l)])

    @property
    def longitud(self) -> float:
        return float(self.s0[-1])

    def ubicar(self, q: np.ndarray, tol: float) -> tuple[int, float] | None:
        for k in range(len(self.l)):
            d = q - self.p[k]
            a = float(d @ self.t[k])
            if -tol <= a <= self.l[k] + tol and abs(_cruz(self.t[k], d)) <= tol:
                return k, float(self.s0[k] + min(max(a, 0.0), self.l[k]))
        return None

    def punto(self, k: int, s: float) -> np.ndarray:
        return self.p[k] + self.t[k] * (s - self.s0[k])


@dataclass
class _Accion:            # fuerza o par concentrado sobre un cuerpo, ubicado en el eje
    s: float
    p: np.ndarray
    f: np.ndarray
    m: float


@dataclass
class _Distribuida:
    k: int
    sa: float
    sb: float
    qa: float
    qb: float
    u: np.ndarray


def _parte_distribuida(eje: _Eje, d: _Distribuida, hasta_s: float, c: np.ndarray) -> tuple[np.ndarray, float]:
    """Fuerza y momento respecto a c de la parte de la carga entre sa y min(sb, hasta_s). Simpson: exacto."""
    b = min(d.sb, hasta_s)
    if b <= d.sa:
        return np.zeros(2), 0.0
    def q(s):
        return d.qa + (d.qb - d.qa) * (s - d.sa) / (d.sb - d.sa)
    def m(s):
        return _cruz(eje.punto(d.k, s) - c, d.u * q(s))
    a, mid = d.sa, (d.sa + b) / 2
    h = (b - a) / 6
    fuerza = d.u * h * (q(a) + 4 * q(mid) + q(b))
    momento = h * (m(a) + 4 * m(mid) + m(b))
    return fuerza, momento


def resolver(sol: SolicitudCuerpos) -> tuple[ValorCuerpos, float]:
    """Devuelve el valor tipado y el número de condición de la matriz (para en_borde_dominio)."""
    ids = [c.id for c in sol.cuerpos]
    if len(set(ids)) != len(ids):
        raise ValueError("Hay dos cuerpos con el mismo id")
    for grupo, nombre in ((sol.apoyos, "apoyos"), (sol.articulaciones_internas, "articulaciones internas")):
        ii = [g.id for g in grupo]
        if len(set(ii)) != len(ii):
            raise ValueError(f"Hay dos {nombre} con el mismo id")
    idx = {c: k for k, c in enumerate(ids)}
    ejes = {c.id: _Eje(c.puntos) for c in sol.cuerpos}
    todos = np.vstack([e.p for e in ejes.values()])
    ref = todos.mean(axis=0)
    lc = max(float(np.ptp(todos, axis=0).max()), 1.0)
    tol = 1e-6 * lc

    def en(cuerpo: str, q, que: str) -> tuple[int, float, np.ndarray]:
        if cuerpo not in ejes:
            raise ValueError(f"{que}: el cuerpo «{cuerpo}» no existe")
        pq = np.array([q.x, q.y])
        u = ejes[cuerpo].ubicar(pq, tol)
        if u is None:
            raise ValueError(f"{que}: el punto ({q.x}, {q.y}) no está sobre el eje del cuerpo «{cuerpo}»")
        return u[0], u[1], pq

    neq = 3 * len(ids)
    columnas: list[np.ndarray] = []
    meta: list[tuple[str, str, int]] = []         # (clase, id, componente)
    acciones: dict[str, list[_Accion]] = {c: [] for c in ids}
    distribuidas: dict[str, list[_Distribuida]] = {c: [] for c in ids}
    pasos: list[str] = []

    def col(cuerpo: str, p: np.ndarray, f: np.ndarray, m: float, signo: float = 1.0) -> np.ndarray:
        v = np.zeros(neq)
        b = 3 * idx[cuerpo]
        v[b:b + 3] += signo * np.array([f[0], f[1], (_cruz(p - ref, f) + m) / lc])
        return v

    dcl = []
    for a in sol.apoyos:
        _, s, p = en(a.cuerpo, a.punto, f"Apoyo {a.id}")
        if a.tipo in ("rodillo", "biela", "cable"):
            columnas.append(col(a.cuerpo, p, _u(a.angulo_grados), 0.0)); meta.append(("apoyo", a.id, 0))
            dcl.append(f"{a.id} ({a.tipo}) en ({a.punto.x:g}, {a.punto.y:g}): 1 incógnita en la dirección {a.angulo_grados:g}°")
        else:
            columnas.append(col(a.cuerpo, p, np.array([1.0, 0.0]), 0.0)); meta.append(("apoyo", a.id, 0))
            columnas.append(col(a.cuerpo, p, np.array([0.0, 1.0]), 0.0)); meta.append(("apoyo", a.id, 1))
            if a.tipo == "empotramiento":
                columnas.append(col(a.cuerpo, p, np.zeros(2), 1.0)); meta.append(("apoyo", a.id, 2))
            dcl.append(f"{a.id} ({a.tipo}) en ({a.punto.x:g}, {a.punto.y:g}): "
                       f"{'Rx, Ry, M' if a.tipo == 'empotramiento' else 'Rx, Ry'}")
    for h in sol.articulaciones_internas:
        c1, c2 = h.cuerpos
        if c1 == c2:
            raise ValueError(f"Rótula {h.id}: une un cuerpo consigo mismo")
        _, _, p = en(c1, h.punto, f"Rótula {h.id}")
        en(c2, h.punto, f"Rótula {h.id}")
        for comp, f in ((0, np.array([1.0, 0.0])), (1, np.array([0.0, 1.0]))):
            columnas.append(col(c1, p, f, 0.0) + col(c2, p, f, 0.0, -1.0)); meta.append(("rotula", h.id, comp))
        dcl.append(f"Rótula {h.id} entre {c1} y {c2}: Hx, Hy (iguales y opuestas sobre cada cuerpo)")

    b = np.zeros(neq)
    cargas_eq: list[tuple[float, float, float, float, float]] = []
    for c in sol.cargas_puntuales:
        _, s, p = en(c.cuerpo, c.punto, "Carga puntual")
        f = np.array([c.fx_kn, c.fy_kn])
        b -= col(c.cuerpo, p, f, 0.0)
        acciones[c.cuerpo].append(_Accion(s, p, f, 0.0))
        cargas_eq.append((p[0], p[1], f[0], f[1], 0.0))
    for c in sol.momentos:
        _, s, p = en(c.cuerpo, c.punto, "Momento aplicado")
        b -= col(c.cuerpo, p, np.zeros(2), c.m_knm)
        acciones[c.cuerpo].append(_Accion(s, p, np.zeros(2), c.m_knm))
        cargas_eq.append((p[0], p[1], 0.0, 0.0, c.m_knm))
    for c in sol.distribuidas:
        ka, sa, _ = en(c.cuerpo, c.desde, "Carga distribuida (desde)")
        kb, sb, _ = en(c.cuerpo, c.hasta, "Carga distribuida (hasta)")
        if sa > sb:
            sa, sb, qa, qb = sb, sa, c.q_fin_kn_m, c.q_inicio_kn_m
        else:
            qa, qb = c.q_inicio_kn_m, c.q_fin_kn_m
        eje = ejes[c.cuerpo]
        k = ka if eje.s0[ka] <= sa < eje.s0[ka + 1] or ka == kb else kb
        if not (eje.s0[k] - tol <= sa and sb <= eje.s0[k + 1] + tol) or sb - sa <= tol:
            raise ValueError("Carga distribuida: «desde» y «hasta» deben estar en el mismo tramo recto del cuerpo y "
                             "ser distintos (divida la carga por tramos)")
        d = _Distribuida(k, sa, sb, qa, qb, _u(c.angulo_grados))
        distribuidas[c.cuerpo].append(d)
        f, m = _parte_distribuida(eje, d, sb, ref)
        bb = np.zeros(neq); bi = 3 * idx[c.cuerpo]
        bb[bi:bi + 3] = [f[0], f[1], m / lc]
        b -= bb
        # resultante equivalente para el chequeo global: fuerza f aplicada donde da el mismo momento respecto a ref
        cargas_eq.append((ref[0], ref[1], f[0], f[1], m))

    A = np.column_stack(columnas) if columnas else np.zeros((neq, 0))
    nunk = A.shape[1]
    sv = np.linalg.svd(A, compute_uv=False) if nunk else np.zeros(0)
    rango = int(np.sum(sv > TOL_RANGO * (sv.max() if sv.size else 1.0)))
    grado = nunk - neq
    pasos.append(f"DCL: {len(ids)} cuerpo(s) rígido(s), {len(sol.apoyos)} apoyo(s), "
                 f"{len(sol.articulaciones_internas)} rótula(s) interna(s).")
    pasos.extend(dcl)
    pasos.append(f"Incógnitas: {nunk}. Ecuaciones de equilibrio: 3 × {len(ids)} = {neq}. "
                 f"Rango de la matriz de equilibrio: {rango}.")

    if rango < neq:
        if nunk < neq:
            expl = (f"Faltan {neq - nunk} restricción(es): el conjunto es un mecanismo y se mueve sin deformarse.")
        else:
            expl = ("Hay suficientes incógnitas, pero están mal dispuestas (reacciones concurrentes en un punto o todas "
                    "paralelas, o una rótula que deja un tramo libre de girar): la geometría es inestable.")
        det = Determinacion(clasificacion="inestable", incognitas=nunk, ecuaciones=neq, rango_matriz_equilibrio=rango,
                            grado_hiperestaticidad=grado, explicacion=expl)
        pasos.append(expl)
        ab = Abstencion(regla="mecanismo", motivo=expl,
                        que_hacer="Agregue o reubique apoyos para restringir los 3 movimientos de cada cuerpo (dos "
                                  "traslaciones y el giro) sin que las reacciones sean concurrentes ni paralelas.")
        return ValorCuerpos(determinacion=det, abstencion=ab, pasos=pasos), 0.0
    if nunk > neq:
        expl = (f"Hiperestática de grado {grado}: hay {grado} incógnita(s) más que ecuaciones de equilibrio. "
                "La estática no reparte las reacciones; hace falta la compatibilidad de deformaciones.")
        det = Determinacion(clasificacion="hiperestatica", incognitas=nunk, ecuaciones=neq, rango_matriz_equilibrio=rango,
                            grado_hiperestaticidad=grado, explicacion=expl)
        pasos.append(expl)
        ab = Abstencion(regla="hiperestatica", motivo=expl,
                        que_hacer="Resuélvala con rigidez (POST /analisis/portico, que pide E, A e I) o con el método de "
                                  "las fuerzas (#1240). Si quería una isostática, revise el tipo de cada apoyo.")
        return ValorCuerpos(determinacion=det, abstencion=ab, pasos=pasos), 0.0

    x = np.linalg.solve(A, b)
    l_real = float(np.ptp(todos, axis=0).max())
    kappa = sensibilidad(A, range(2, neq, 3), lc / l_real if l_real > 0 else 1.0)
    det = Determinacion(clasificacion="isostatica", incognitas=nunk, ecuaciones=neq, rango_matriz_equilibrio=rango,
                        grado_hiperestaticidad=0,
                        explicacion="Isostática: tantas incógnitas como ecuaciones y la matriz de equilibrio tiene rango "
                                    "completo; la solución es única.")
    pasos.append(det.explicacion)
    escala = max(float(np.abs(b).max()), 1e-12)
    residuo_cuerpo = float(np.abs(A @ x - b).max() / escala) if np.abs(b).max() > 0 else float(np.abs(A @ x - b).max())

    reacciones: list[Reaccion] = []
    rot: dict[str, np.ndarray] = {}
    reac_eq: list[tuple[float, float, float, float, float]] = []
    pos = 0
    for a in sol.apoyos:
        _, s, p = en(a.cuerpo, a.punto, f"Apoyo {a.id}")
        if a.tipo in ("rodillo", "biela", "cable"):
            val = float(x[pos]); pos += 1
            f = _u(a.angulo_grados) * val
            if a.tipo == "cable" and val < -TOL_RESIDUO * escala:
                expl = (f"El cable {a.id} resulta en compresión ({val:.4g} kN): un cable no la resiste, así que el "
                        "equilibrio supuesto no existe.")
                pasos.append(expl)
                return ValorCuerpos(determinacion=det, abstencion=Abstencion(
                    regla="cable_en_compresion", motivo=expl,
                    que_hacer="Cambie el cable por una biela (barra que resiste compresión) o revise la geometría y "
                              "las cargas."), pasos=pasos), kappa
            reacciones.append(Reaccion(apoyo=a.id, tipo=a.tipo, rx_kn=float(f[0]), ry_kn=float(f[1]), m_knm=0.0,
                                       axial_kn=val if a.tipo != "rodillo" else None))
            mz = 0.0
        else:
            f = np.array([x[pos], x[pos + 1]]); pos += 2
            mz = 0.0
            if a.tipo == "empotramiento":
                mz = float(x[pos]); pos += 1
            reacciones.append(Reaccion(apoyo=a.id, tipo=a.tipo, rx_kn=float(f[0]), ry_kn=float(f[1]), m_knm=mz))
        acciones[a.cuerpo].append(_Accion(s, p, np.asarray(f, float), mz))
        reac_eq.append((p[0], p[1], float(f[0]), float(f[1]), mz))
    fuerzas_rot: list[FuerzaRotula] = []
    for h in sol.articulaciones_internas:
        f = np.array([x[pos], x[pos + 1]]); pos += 2
        c1, c2 = h.cuerpos
        for cuerpo, signo in ((c1, 1.0), (c2, -1.0)):
            _, s, p = en(cuerpo, h.punto, f"Rótula {h.id}")
            acciones[cuerpo].append(_Accion(s, p, signo * f, 0.0))
            fuerzas_rot.append(FuerzaRotula(articulacion=h.id, sobre_cuerpo=cuerpo, hx_kn=float(signo * f[0]),
                                            hy_kn=float(signo * f[1])))
    for r in reacciones:
        pasos.append(f"{r.apoyo}: Rx = {r.rx_kn:.4g} kN, Ry = {r.ry_kn:.4g} kN"
                     + (f", M = {r.m_knm:.4g} kN·m" if r.tipo == "empotramiento" else "")
                     + (f", fuerza axial = {r.axial_kn:.4g} kN" if r.axial_kn is not None else ""))
    eq = equilibrio_2d(cargas_eq, reac_eq)
    pasos.append(f"Chequeo independiente: ΣFx = {eq.suma_fx_kn:.3g} kN, ΣFy = {eq.suma_fy_kn:.3g} kN, "
                 f"ΣM = {eq.suma_m_knm:.3g} kN·m (residuo relativo {eq.residuo_relativo:.1e}).")
    if not eq.cierra or residuo_cuerpo > TOL_RESIDUO:
        raise ValueError(f"Abstención: el equilibrio no cierra (residuo global {eq.residuo_relativo:.2e}, por cuerpo "
                         f"{residuo_cuerpo:.2e}); el sistema está mal condicionado.")

    diagramas = [_diagrama(cid, ejes[cid], acciones[cid], distribuidas[cid], sol.puntos_por_tramo, tol)
                 for cid in ids]
    valor = ValorCuerpos(determinacion=det, reacciones=reacciones, fuerzas_rotulas=fuerzas_rot or None,
                         diagramas=diagramas, equilibrio=eq, residuo_por_cuerpo_max=residuo_cuerpo, pasos=pasos)
    return valor, kappa


def _diagrama(cid: str, eje: _Eje, acc: list[_Accion], dist: list[_Distribuida], npt: int, tol: float) -> DiagramaCuerpo:
    muestras: list[tuple[int, float, bool]] = []
    for k in range(len(eje.l)):
        for s in np.linspace(eje.s0[k], eje.s0[k + 1], npt):
            muestras.append((k, float(s), False))
        for a in acc:                                   # salto en cada fuerza o par concentrado del tramo
            if eje.s0[k] - tol <= a.s < eje.s0[k + 1] - tol:
                muestras.append((k, a.s, True))
        for d in dist:
            if d.k == k:
                muestras += [(k, d.sa, False), (k, d.sb, False)]
    muestras = sorted(set(muestras), key=lambda m: (m[1], m[0], m[2]))
    def evaluar(k: int, s: float, incl: bool) -> PuntoDiagrama:
        c = eje.punto(k, s)
        f = np.zeros(2); mo = 0.0
        for a in acc:
            if a.s < s - tol or (incl and abs(a.s - s) <= tol):
                f += a.f
                mo += _cruz(a.p - c, a.f) + a.m
        for d in dist:
            fd, md = _parte_distribuida(eje, d, s, c)
            f += fd; mo += md
        return PuntoDiagrama(s_m=s, x_m=float(c[0]), y_m=float(c[1]), n_kn=_limpio(-float(f @ eje.t[k])),
                             v_kn=_limpio(float(f @ eje.n[k])), m_knm=_limpio(-mo))

    pts = [evaluar(*m) for m in muestras]
    # dM/ds = V en un tramo recto: donde V cambia de signo entre dos muestras sin fuerza concentrada en medio, el
    # extremo de M está en la raíz de V. Se busca por bisección para que M máx no dependa del muestreo.
    extra = []
    for (k1, s1, _), (k2, s2, i2), p1, p2 in zip(muestras, muestras[1:], pts, pts[1:]):
        if k1 != k2 or i2 or s2 - s1 <= tol or p1.v_kn * p2.v_kn >= 0:
            continue
        if any(s1 - tol <= a.s <= s2 + tol for a in acc):
            continue
        a_, b_ = s1, s2
        for _ in range(60):
            mid = (a_ + b_) / 2
            if evaluar(k1, mid, False).v_kn * p1.v_kn > 0:
                a_ = mid
            else:
                b_ = mid
        extra.append(evaluar(k1, (a_ + b_) / 2, False))
    pts = sorted(pts + extra, key=lambda p: p.s_m)
    ms = [p.m_knm for p in pts]
    imax, imin = int(np.argmax(ms)), int(np.argmin(ms))
    return DiagramaCuerpo(cuerpo=cid, puntos=pts, n_max_abs_kn=max(abs(p.n_kn) for p in pts),
                          v_max_abs_kn=max(abs(p.v_kn) for p in pts), m_max_kn_m=ms[imax], m_min_kn_m=ms[imin],
                          s_m_max_m=pts[imax].s_m, s_m_min_m=pts[imin].s_m)


def _limpio(v: float) -> float:
    return 0.0 if abs(v) < 1e-9 else float(v)
