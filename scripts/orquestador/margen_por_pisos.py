"""#1575: ¿cuánto margen de costo le queda a un método aprendido frente al optimizador de pórticos por pisos?

Cada caso es un pórtico sintético con semilla. Se compara el optimizador (900, 1200 y 2000 unidades de trabajo) con el mejor
diseño conocido: el mínimo entre esos tres y dos recocidos con verificación exacta, uno desde el mejor diseño y otro desde el de
900 unidades. «Mejor conocido» no es óptimo demostrado. El recocido corta por reloj: su resultado puede variar entre máquinas.

Uso, desde packages/orquestador:  python ../../scripts/orquestador/margen_por_pisos.py CASO [SEGUNDOS]
Los casos publicados son 100 a 123, con 40 s por recocido (margen_por_pisos_resultados.json).
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
import time

CIUDADES = (("Pereira", "Risaralda", "DES"), ("Medellín", "Antioquia", "DMO"), ("Cali", "Valle del Cauca", "DES"),
            ("Barranquilla", "Atlántico", "DMI"))
PISOS = (3, 4, 5, 6, 8, 10)
PRESUPUESTOS = (900, 1200, 2000)


def portico(caso: int, r: random.Random) -> dict:
    """Datos del pórtico sintético; `r` es el generador del caso y queda listo para el recocido."""
    ciudad, n = CIUDADES[caso % 4], PISOS[caso % 6]
    return dict(luces_m=tuple(round(r.uniform(4.5, 7.5), 1) for _ in range(r.randint(2, 4))),
                alturas_piso_m=(r.choice([3.2, 3.6, 4.0]),) + (3.0,) * (n - 1), carga_muerta_kn_m=round(r.uniform(15, 28), 1),
                carga_viva_kn_m=round(r.uniform(5, 12), 1), municipio=ciudad[0], departamento=ciudad[1],
                perfil_suelo=r.choice("CD"), capacidad=ciudad[2], calidad_concreto="4000")


def vecino(x, dims, r):
    """Mueve un atributo un paso en un piso o en un bloque de pisos seguidos; a veces cambia además otro piso."""
    n, y = len(x), [list(s) for s in x]
    j, k = r.randrange(n), r.randrange(3)
    fin, d = (r.randint(j, n - 1) if r.random() < 0.4 else j), r.choice((-1, 1))
    for q in range(j, fin + 1):
        y[q][k] = min(dims[k] - 1, max(0, y[q][k] + d))
    if r.random() < 0.35:
        q, k = r.randrange(n), r.randrange(3)
        y[q][k] = min(dims[k] - 1, max(0, y[q][k] + r.choice((-1, 1))))
    return tuple(map(tuple, y))


def recocer(inicio, costo, dims, r, segundos: float) -> float:
    act, ca = inicio, costo(inicio)
    mejor, t0 = ca, time.perf_counter()
    while (f := (time.perf_counter() - t0) / segundos) < 1:
        y = vecino(act, dims, r)
        if y == act or any(y[q][0] < y[q + 1][0] for q in range(len(y) - 1)):       # la columna no crece hacia arriba
            continue
        c = costo(y)
        if c < ca or (c < math.inf and r.random() < math.exp(-(c / ca - 1) / (0.012 * (1 - f) + 5e-4))):
            act, ca = y, c
        mejor = min(mejor, c)
    return mejor


def medir(caso: int, segundos: float) -> dict:
    sys.path.insert(0, os.getcwd())
    from src import diseno_integral as di, diseno_por_pisos as pp, diseno_portico as dp
    from src.diseno_inverso import FC_MPA_POR_CALIDAD
    r = random.Random(1000 + caso)
    p = dp.ProyectoPortico(**portico(caso, r))
    informes = {b: pp.diseno_por_pisos(p, presupuesto_trabajo=b, limite_tiempo_s=1e9) for b in PRESUPUESTOS}
    o = {"caso": caso, "pisos": len(p.alturas_piso_m), "municipio": p.municipio,
         **{f"costo_{b}": i.optimo and i.optimo.costo for b, i in informes.items()},
         **{f"segundos_{b}": i.diagnostico["t_total_s"] for b, i in informes.items()}}
    hallados = [i.optimo for i in informes.values() if i.optimo]
    if not hallados:
        return {**o, "mejor": None}
    cap, info = dp._capacidad(p)
    ctx, fc = dp._ctx_sismico(p, cap, info), FC_MPA_POR_CALIDAD[p.calidad_concreto]
    mat = di._viga.Materiales(fc=fc, fy=p.fy_mpa, fyt=p.fy_mpa)
    C, B, H = pp.COLUMNAS_MM, pp.BASES_MM, pp.ALTURAS_MM

    def recocido(desde) -> float:
        cache: dict = {}

        def costo(x):
            if x not in cache:
                ev = pp.evaluar_asignacion(p, tuple(pp.Seccion(float(C[a]), float(B[b]), float(H[c])) for a, b, c in x), cap, ctx,
                                           mat, descartar_por_deriva=True)
                cache[x] = ev.costo if ev.factible else math.inf
            return cache[x]
        return recocer(tuple((C.index(s.c), B.index(s.b), H.index(s.h)) for s in desde.asignacion), costo, (len(C), len(B), len(H)), r, segundos)
    inicios = [min(hallados, key=lambda e: e.costo)] + ([informes[900].optimo] if informes[900].optimo else [])
    return {**o, "mejor": min([e.costo for e in hallados] + [recocido(e) for e in inicios])}


if __name__ == "__main__":
    print(json.dumps(medir(int(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 40.0), ensure_ascii=False))
