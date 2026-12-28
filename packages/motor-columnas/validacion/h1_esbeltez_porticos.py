"""H1 de #490 (preregistrada antes de medir): en columnas de concreto de edificaciones usuales (altura de piso 2,4 a 3,6 m),
la esbeltez no gobierna en más del 80 % de los diseños del barrido de pórticos: k·ℓu/r ≤ 22, o magnificación δns < 1,05.

Muestra: n pórticos aleatorios (semilla 490) diseñados por orquestador.diseno_integral (vigas y columnas de mínimo costo).
En cada óptimo se reconstruye la demanda de columnas y se mide k·ℓu/r (r = 0,3h, C.10.10.1.2) y δns máximo sobre los puntos
de diseño, con la misma fórmula del motor (C.10.10.6). El motor toma para δns el mismo k·ℓu del pórtico con
desplazamiento (k ≥ 1, conservador); C.10.10.6.3 permite k = 1,0 para δns. Se reportan las dos lecturas: la primaria es
la del motor (la que produce el diseño entregado). Uso: python h1_esbeltez_porticos.py <raiz repo> <n> <salida.json>
"""
import json
import math
import random
import sys
import time

raiz = sys.argv[1]
sys.path.insert(0, raiz + "/packages/orquestador")
import numpy as np  # noqa: E402

from src import diseno_integral as di  # noqa: E402
from src import diseno_portico as dp  # noqa: E402

col = di._col
rnd = random.Random(490)
filas = []
t0 = time.time()
for i in range(int(sys.argv[2])):
    pisos = rnd.choice([2, 3, 4, 5, 6])
    hp = rnd.choice([2.4, 2.7, 3.0, 3.3, 3.6])
    nl = rnd.choice([1, 2, 3])
    luz = rnd.choice([3.5, 4.5, 5.5, 6.5])
    cap = rnd.choice(["DMO", "DES"])
    kw = dict(luces_m=(luz,) * nl, alturas_piso_m=(hp,) * pisos, carga_muerta_kn_m=rnd.uniform(15, 35),
              carga_viva_kn_m=rnd.uniform(5, 12), capacidad=cap,
              fuerzas_laterales_kn=tuple(rnd.uniform(20, 60) * (k + 1) for k in range(pisos)))
    caso = {"i": i, "pisos": pisos, "h_piso_m": hp, "luces": nl, "luz_m": luz, "capacidad": cap}
    try:
        inf = di.diseno_integral(dp.ProyectoPortico(**kw), top=1)
    except Exception as e:  # se reporta, no se oculta
        caso["error"] = f"{type(e).__name__}: {str(e)[:120]}"
        filas.append(caso)
        continue
    o = inf.optimo
    if o is None:
        caso["sin_optimo"] = True
        filas.append(caso)
        continue
    p = dp.ProyectoPortico(**{**kw, "columna_mm": (o.c, o.c)})
    mat = di._viga.Materiales(fc=di.FC_MPA_POR_CALIDAD[p.calidad_concreto], fy=p.fy_mpa, fyt=p.fy_mpa)
    lote, tpl, *_r = dp._lote_vectorizado(p, dp._ctx_sismico(p, *dp._capacidad(p)), np.array([o.b]), np.array([o.h]),
                                          con_columnas=True)
    dem, _q = di.demanda_columnas(p, tpl, lote, 0, o.c, o.b, o.h, mat, True)
    esb = dem.k_lu_max_m * 1000 / (0.3 * o.c)
    ec = 4700 * math.sqrt(mat.fc)
    pc = math.pi ** 2 * 0.4 * ec * o.c ** 4 / 12 / (1 + dem.beta_dns) / (dem.k_lu_max_m * 1000) ** 2 / 1e3
    pu_max = float(np.maximum(dem.P, 0).max())
    dns = 1 / (1 - pu_max / (col.PHI_RIGIDEZ * pc))
    lu_m = hp - o.h / 1000                                        # k = 1,0 para δns (C.10.10.6.3 lo permite)
    pc1 = pc * (dem.k_lu_max_m / lu_m) ** 2
    dns_k1 = 1 / (1 - pu_max / (col.PHI_RIGIDEZ * pc1))
    caso.update(c_mm=o.c, k_lu_m=round(dem.k_lu_max_m, 3), esbeltez=round(esb, 2), delta_ns=round(dns, 4),
                delta_s=round(dem.delta_s, 4), pu_max_kN=round(pu_max, 1), pc_kN=round(pc, 1),
                delta_ns_k1=round(dns_k1, 4),
                gobierna_esbeltez=bool(esb > col.ESBELTEZ_SIN_EFECTO and dns >= 1.05),
                gobierna_esbeltez_k1=bool(esb > col.ESBELTEZ_SIN_EFECTO and dns_k1 >= 1.05))
    filas.append(caso)
    print(i, caso, f"{time.time() - t0:.0f}s", flush=True)
ok = [f for f in filas if "esbeltez" in f]
n_gob = sum(f["gobierna_esbeltez"] for f in ok)
res = {"hipotesis": "H1 #490: la esbeltez no gobierna en > 80 % de los óptimos", "n": len(filas), "con_optimo": len(ok),
       "gobierna_esbeltez": n_gob, "fraccion_no_gobierna": (1 - n_gob / len(ok)) if ok else None,
       "gobierna_esbeltez_k1": sum(f["gobierna_esbeltez_k1"] for f in ok),
       "esbeltez_mayor_22": sum(f["esbeltez"] > 22 for f in ok), "filas": filas}
json.dump(res, open(sys.argv[3], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print({k: v for k, v in res.items() if k != "filas"})
