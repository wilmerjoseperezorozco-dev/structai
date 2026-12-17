"""F2c de #1203, validación V2 del preregistro (docs/investigacion/TOPOLOGIA_F2C_PREREGISTRO_2026-12.md, §3).

TxDOT 5-5253-01-1 (Williams, Deschenes y Bayrak, 2012), Ej. 4, zapata sobre 4 caissons, primer caso de carga.
Datos transcritos a mano de las páginas del PDF (no se distribuye el PDF):
- p. 230, Fig. 8.1: zapata 16 × 16 × 5 ft, columna 7,50 × 6,25 ft centrada, caissons Ø 4 ft a sDS = 10,50 ft.
- p. 234, Fig. 8.5: cargas A y D a 1,72 ft de la cara izquierda y a 1,56 ft de las caras (cuartos de Dcol);
  B y C a 0,30 ft de la cara derecha y a 1,58 ft de las caras.
- p. 235: FA = FD = 1 763,6 k (compresión), FB = FC = 339,1 k (tensión).
- p. 240: tirantes inferiores a 5,4 in del fondo; nodos A y D a 6,0 in de la cara superior.
- p. 237, Fig. 8.8: fuerzas publicadas de las 16 barras y reacciones R1 = R4 = 1 165,0 k, R2 = R3 = 259,5 k.
Origen en el centro de la planta; x según la Fig. 8.9 (E y H del lado comprimido), z hacia arriba.

Corrida preregistrada: verificar_3d de puntal_tensor_3d con esa cercha. Corrida exploratoria (NO preregistrada,
declarada así en el anexo): equilibrio de nudos por mínimos cuadrados con reacciones solo verticales, para saber si la
cercha publicada tiene solución única para esta carga aunque no sea isostática en general.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src.puntal_tensor_3d import Apoyo3D, Barra3D, Modelo3D, verificar_3d  # noqa: E402

FT, KIP = 0.3048, 4.4482216152605
ZB, ZT = 5.4 / 12, 5.0 - 6.0 / 12
XA, XB = -3.75 + 1.72, 3.75 - 0.30
YA, YB = 3.125 - 1.5625, 3.125 - 1.58
S = 10.5 / 2
NODOS_FT = {"A": (XA, -YA, ZT), "D": (XA, YA, ZT), "B": (XB, -YB, ZT), "C": (XB, YB, ZT),
            "I": (XB, -YB, ZB), "J": (XB, YB, ZB),
            "E": (-S, -S, ZB), "F": (S, -S, ZB), "G": (S, S, ZB), "H": (-S, S, ZB)}
PUBLICADO_K = {"AD": -1295.3, "AE": -1827.3, "DH": -1827.3, "AF": -583.9, "DG": -583.9, "AI": -570.7,
               "DJ": -570.7, "BI": 339.1, "CJ": 339.1, "EF": 925.7, "GH": 925.7, "EH": 1060.7, "FG": 1182.9,
               "FI": -1052.1, "GJ": -1052.1, "IJ": -948.4}
CARGAS_K = {"A": (0, 0, -1763.6), "D": (0, 0, -1763.6), "B": (0, 0, 339.1), "C": (0, 0, 339.1)}
REAC_K = {"E": 1165.0, "H": 1165.0, "F": 259.5, "G": 259.5}


def modelo(restricciones=("z",)) -> Modelo3D:
    nodos = {n: tuple(c * FT for c in p) for n, p in NODOS_FT.items()}
    # áreas de puntal ficticias (1 m²): la V2 compara fuerzas, no resistencias (preregistro §2)
    barras = tuple(Barra3D(k[0], k[1], "tensor") if v > 0 else Barra3D(k[0], k[1], "puntal", 1e6, 1e6)
                   for k, v in PUBLICADO_K.items())
    cargas = {n: tuple(c * KIP for c in v) for n, v in CARGAS_K.items()}
    apoyos = {n: Apoyo3D(restricciones, area_mm2=math.pi * (4 * FT * 1000) ** 2 / 4) for n in "EFGH"}
    return Modelo3D(nodos, barras, cargas, apoyos, fc_mpa=24.8)   # 3,6 ksi, valor usual de TxDOT citado en p. 232; no influye en fuerzas


def minimos_cuadrados():
    ids = list(NODOS_FT)
    pos = {n: k for k, n in enumerate(ids)}
    cols = list(PUBLICADO_K) + [f"R{n}" for n in "EFGH"]
    A = np.zeros((3 * len(ids), len(cols)))
    for c, k in enumerate(PUBLICADO_K):
        pi, pj = np.array(NODOS_FT[k[0]]), np.array(NODOS_FT[k[1]])
        u = (pj - pi) / np.linalg.norm(pj - pi)
        A[3 * pos[k[0]]:3 * pos[k[0]] + 3, c] += u
        A[3 * pos[k[1]]:3 * pos[k[1]] + 3, c] -= u
    for c, n in enumerate("EFGH", start=len(PUBLICADO_K)):
        A[3 * pos[n] + 2, c] = 1.0
    f = np.zeros(3 * len(ids))
    for n, v in CARGAS_K.items():
        f[3 * pos[n]:3 * pos[n] + 3] -= np.array(v, float)
    x, *_ = np.linalg.lstsq(A, f, rcond=None)
    return dict(zip(cols, x)), np.linalg.matrix_rank(A), len(cols), float(np.max(np.abs(A @ x - f)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for r in (("z",), ("x", "y", "z")):
        res = verificar_3d(modelo(r))
        print(f"preregistrada, apoyos {r}: {res.estado} — {res.motivo_abstencion}")
    x, rango, n, resid = minimos_cuadrados()
    print(f"exploratoria: rango {rango} de {n} incógnitas, residuo máx {resid:.2e} k")
    peor = 0.0
    for k, v in PUBLICADO_K.items():
        e = (x[k] - v) / abs(v)
        peor = max(peor, abs(e))
        print(f"  {k}: {x[k]:9.1f} k  publicado {v:9.1f}  error {100 * e:+.2f} %")
    for n, v in REAC_K.items():
        print(f"  R{n}: {x['R' + n]:9.1f} k  publicado {v:9.1f}")
    print(f"peor error relativo en barras: {100 * peor:.2f} %")
