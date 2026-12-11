"""Genera la tabla de paridad entre el motor Python de vigas y su traducción a C++ (wasm/viga.cpp).

Recorre una malla fija de casos con packages/motor-concreto/src/viga.py y guarda entradas y resultados en
wasm/paridad_viga.json. Dos pruebas la usan: test_paridad_viga_wasm.py comprueba que el motor Python sigue dando la
tabla, y paridad.test.mjs que el WebAssembly da lo mismo. Uso, desde la raíz del repo:

    python apps/web/wasm/generar_paridad.py
"""
import itertools
import json
import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "packages" / "motor-concreto"))

from src.viga import Cargas, Materiales, Seccion, verificar  # noqa: E402

SALIDA = Path(__file__).with_name("paridad_viga.json")

# El orden de las verificaciones en viga.cpp; Av,mín solo aparece en Python cuando Vu > φVc/2 (C.11.4.6.1).
ORDEN = ["Flexión φMn ≥ Mu", "Ductilidad εt ≥ 0,005", "As ≥ As,mín", "Separación libre entre barras",
         "Cortante φ(Vc+Vs) ≥ Vu", "Vs ≤ 0,66√f'c·b·d", "Separación de estribos s ≤ s,máx", "Av ≥ Av,mín",
         "Altura mínima h ≥ l/16 (sin verificar deflexiones)"]


def _num(x: float):
    return None if math.isinf(x) else x            # JSON no tiene infinito: null significa +∞


def casos():
    secciones = [(250, 400, 2, "4", "3", 150, 2, 40), (300, 500, 4, "5", "3", 200, 2, 40),
                 (350, 600, 3, "7", "4", 120, 2, 50), (400, 800, 6, "8", "4", 250, 4, 40),
                 (200, 350, 1, "6", "3", 100, 2, 30), (300, 450, 5, "10", "3", 300, 2, 40)]
    materiales = [(21, 420, 420), (28, 420, 280), (35, 550, 550)]
    cargas = [(0, 0, 3.0), (10, 5, 4.5), (25, 18, 6.0), (60, 40, 8.5)]
    for sec, mat, car in itertools.product(secciones, materiales, cargas):
        yield sec, mat, car


def generar() -> list[dict]:
    filas = []
    for (b, h, n, dia, est, s, ramas, rec), (fc, fy, fyt), (D, L, luz) in casos():
        r = verificar(Seccion(b, h, n, dia, est, s, ramas, rec), Materiales(fc, fy, fyt), Cargas(D, L, luz))
        por_nombre = {v.nombre: v for v in r.verificaciones}
        assert set(por_nombre) <= set(ORDEN), set(por_nombre) - set(ORDEN)
        verifs = [None if nombre not in por_nombre else
                  [_num(por_nombre[nombre].demanda), _num(por_nombre[nombre].capacidad), por_nombre[nombre].cumple]
                  for nombre in ORDEN]
        filas.append({
            "entrada": [b, h, n, int(dia), int(est), s, ramas, rec, fc, fy, fyt, D, L, luz],
            "wu": r.wu, "Mu": r.Mu, "Vu": r.Vu, "cumple": r.cumple, "verificaciones": verifs,
        })
    return filas


if __name__ == "__main__":
    SALIDA.write_text(json.dumps({"orden": ORDEN, "casos": generar()}, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")
    print(f"{SALIDA.name}: {len(generar())} casos")
