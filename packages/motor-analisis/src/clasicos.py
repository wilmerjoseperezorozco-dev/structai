"""Pendiente-deflexión y distribución de momentos de Cross en pórticos sin ladeo (#1240 F3).

Barras axialmente indeformables y nudos sin traslación: las únicas incógnitas son los giros de los nudos. En cada
extremo no articulado, M = k_ii·θi + k_ij·θj + MEP, con la rigidez local condensada (4EI/L y 2EI/L; 3EI/L si el otro
extremo está articulado) y los momentos de empotramiento perfecto MEP del pórtico (también condensados). Momentos
antihorarios positivos sobre el extremo de la barra.

- Pendiente-deflexión: equilibrio de cada nudo Σ M_extremos = M_aplicado, resuelto directamente.
- Cross: se libera nudo por nudo el desbalance con los factores de distribución k/Σk y se transmite al otro extremo
  con el factor de transporte k_ij/k_ii (½, o 0 hacia un extremo articulado), hasta que el desbalance es despreciable.

Antes de resolver se comprueba que no hay ladeo: con barras inextensibles y los apoyos dados, ningún nudo puede
trasladarse. Si puede, el motor se abstiene (Cross sin la corrección por ladeo daría momentos falsos).

Verificación independiente (#1245): los momentos de extremo de los dos métodos se comparan con la rigidez directa del
mismo pórtico con A × 10⁶ (barras prácticamente inextensibles).
"""
from __future__ import annotations

import numpy as np

from .portico import Caso, Elemento, Portico

CICLOS_MAX = 20000
TOL_CROSS = 1e-12
TOL_VERIFICACION = 1e-5
FACTOR_AXIAL = 1e6


def hay_ladeo(modelo: Portico) -> list[int]:
    """Nudos que pueden trasladarse con barras inextensibles (vacío si no hay ladeo)."""
    n = len(modelo.nodos)
    libres = [3 * k + d for k in range(n) for d in (0, 1) if not (k in modelo.apoyos and modelo.apoyos[k][d])]
    if not libres:
        return []
    col = {g: c for c, g in enumerate(libres)}
    filas = []
    for e in modelo.elementos:
        a, b = modelo.nodos[e.i], modelo.nodos[e.j]
        L = modelo.longitud(e)
        c, s = (b.x - a.x) / L, (b.y - a.y) / L
        f = np.zeros(len(libres))
        for g, v in ((3 * e.i, -c), (3 * e.i + 1, -s), (3 * e.j, c), (3 * e.j + 1, s)):
            if g in col:
                f[col[g]] += v
        filas.append(f)
    C = np.array(filas)
    _, sv, vt = np.linalg.svd(C) if C.size else (None, np.array([]), np.eye(len(libres)))
    rango = int(np.sum(sv > 1e-10 * (sv.max() if sv.size else 1.0)))
    if rango == len(libres):
        return []
    nulo = vt[rango:]
    mov = np.abs(nulo).max(axis=0) > 1e-9
    return sorted({libres[c] // 3 for c in range(len(libres)) if mov[c]})


def _rigideces(modelo: Portico, caso: Caso):
    """Por elemento: k condensada (3×3 en los giros [θi, θj]) y MEP [Mi, Mj]."""
    qs = {idx: modelo._q_local(idx, w) for idx, w in caso.uniformes.items()}
    out = []
    for idx, e in enumerate(modelo.elementos):
        L = modelo.longitud(e)
        f0 = modelo._f0(qs[idx], L) if idx in qs else np.zeros(6)
        kc, fc = modelo._condensar(e, modelo._k_local(e, L), f0)
        out.append((np.array([[kc[2, 2], kc[2, 5]], [kc[5, 2], kc[5, 5]]]), np.array([fc[2], fc[5]])))
    return out


def resolver(modelo: Portico, caso: Caso) -> dict:
    lad = hay_ladeo(modelo)
    if lad:
        raise ValueError(f"Abstención: el pórtico puede ladearse (nudos {lad} se trasladan con barras inextensibles); "
                         "Cross y pendiente-deflexión sin la corrección por ladeo no aplican. Restrinja la traslación "
                         "o use /analisis/portico")
    for k, (fx, fy, mz) in caso.nodales.items():
        if mz and k in modelo.giro_liberado:
            raise ValueError(f"Mecanismo: momento aplicado en el nudo {k}, articulado en todas sus barras")
    rig = _rigideces(modelo, caso)
    giros = [k for k in range(len(modelo.nodos))
             if not (k in modelo.apoyos and modelo.apoyos[k][2]) and k not in modelo.giro_liberado]
    pos = {k: c for c, k in enumerate(giros)}
    ng = len(giros)
    # Pendiente-deflexión: K·θ = M_aplicado − Σ MEP
    K = np.zeros((ng, ng)); b = np.zeros(ng)
    for k in giros:
        b[pos[k]] += caso.nodales.get(k, (0.0, 0.0, 0.0))[2]
    for e, (k2, mep) in zip(modelo.elementos, rig):
        ext = (e.i, e.j)
        for a in (0, 1):
            if ext[a] in pos:
                b[pos[ext[a]]] -= mep[a]
                for c in (0, 1):
                    if ext[c] in pos:
                        K[pos[ext[a]], pos[ext[c]]] += k2[a, c]
    theta = np.linalg.solve(K, b) if ng else np.zeros(0)
    th = {k: theta[pos[k]] for k in giros}
    giro_todos = {k: 0.0 for k in range(len(modelo.nodos))}    # restringidos o articulados: sin giro de nudo
    giro_todos.update(th)
    m_pd = []
    for e, (k2, mep) in zip(modelo.elementos, rig):
        t = np.array([giro_todos[e.i], giro_todos[e.j]])
        m_pd.append(k2 @ t + mep)
    # Cross
    M = [mep.copy() for _, mep in rig]
    sumk = {k: 0.0 for k in giros}
    for e, (k2, _) in zip(modelo.elementos, rig):
        for a, nd in enumerate((e.i, e.j)):
            if nd in sumk:
                sumk[nd] += k2[a, a]
    factores = []
    for idx, (e, (k2, _)) in enumerate(zip(modelo.elementos, rig)):
        for a, nd in enumerate((e.i, e.j)):
            if nd in sumk and k2[a, a] > 0:
                factores.append(dict(nudo=nd, elemento=idx, extremo="i" if a == 0 else "j", rigidez=float(k2[a, a]),
                                     factor=float(k2[a, a] / sumk[nd]),
                                     transporte=float(k2[1 - a, a] / k2[a, a])))
    escala = max([abs(x) for m in M for x in m] + [abs(caso.nodales.get(k, (0, 0, 0))[2]) for k in giros] + [1e-12])
    ciclos = 0
    while ng:
        maxdes = 0.0
        for nd in giros:
            des = caso.nodales.get(nd, (0.0, 0.0, 0.0))[2] - sum(
                M[idx][a] for idx, e in enumerate(modelo.elementos) for a, x in enumerate((e.i, e.j)) if x == nd)
            maxdes = max(maxdes, abs(des))
            if sumk[nd] == 0:
                continue
            for idx, e in enumerate(modelo.elementos):
                k2 = rig[idx][0]
                for a, x in enumerate((e.i, e.j)):
                    if x == nd and k2[a, a] > 0:
                        dm = des * k2[a, a] / sumk[nd]
                        M[idx][a] += dm
                        M[idx][1 - a] += dm * k2[1 - a, a] / k2[a, a]
        ciclos += 1
        if maxdes <= TOL_CROSS * escala:
            break
        if ciclos >= CICLOS_MAX:
            raise ValueError("Abstención: Cross no convergió en el número máximo de ciclos")
    # Verificación: rigidez directa con barras casi inextensibles
    rigido = Portico(modelo.nodos, [Elemento(e.i, e.j, e.E, e.A * FACTOR_AXIAL, e.I, e.rotula_i, e.rotula_j)
                                    for e in modelo.elementos], modelo.apoyos)
    r = rigido.resolver(caso)
    m_k = [np.array([r.f_extremos[i][2], r.f_extremos[i][5]]) for i in range(len(modelo.elementos))]
    esc = max(max(float(np.abs(m).max()) for m in m_k), 1e-12)
    res_c = max(float(np.abs(a - b).max()) for a, b in zip(M, m_k)) / esc
    res_p = max(float(np.abs(a - b).max()) for a, b in zip(m_pd, m_k)) / esc
    if max(res_c, res_p) > TOL_VERIFICACION:
        raise ValueError(f"Abstención: Cross ({res_c:.2e}) o pendiente-deflexión ({res_p:.2e}) no coinciden con la "
                         "rigidez directa")
    return dict(giros=th, m_cross=M, m_pd=m_pd, m_rigidez=m_k, mep=[m for _, m in rig], factores=factores,
                ciclos=ciclos, residuo_cross=res_c, residuo_pd=res_p, giros_rigidez={k: float(r.u[k, 2]) for k in giros})
