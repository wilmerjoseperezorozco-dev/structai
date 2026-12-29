"""
Compara la respuesta de un endpoint con la salida esperada de un ejemplo.

Lo usan `llamar.py` (contra la API real) y `apps/api/tests/test_ejemplos.py`
(en el CI, sin red). Solo biblioteca estándar.

Formato de salida_esperada.json:
    {"fuente": "...", "tolerancia_relativa": 0.01, "tolerancia_absoluta": 1e-6 (opcional),
     "valores": [{"ruta": "a.b.0.c", "esperado": 1.23, "calculo": "..."}]}
La ruta recorre claves de diccionario e índices de lista separados por punto.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

CARPETA = Path(__file__).resolve().parent


def ejemplos() -> list[Path]:
    return sorted(p for p in CARPETA.iterdir() if (p / "entrada.json").exists())


def leer(carpeta: Path) -> tuple[dict, dict]:
    entrada = json.loads((carpeta / "entrada.json").read_text(encoding="utf-8"))
    esperado = json.loads((carpeta / "salida_esperada.json").read_text(encoding="utf-8"))
    return entrada, esperado


def extraer(respuesta, ruta: str):
    actual = respuesta
    for parte in ruta.split("."):
        actual = actual[int(parte)] if isinstance(actual, list) else actual[parte]
    return actual


def comparar(respuesta: dict, esperado: dict) -> list[str]:
    """Lista de diferencias; vacía si todo cuadra dentro de la tolerancia."""
    rel = esperado.get("tolerancia_relativa", 0.0)
    abso = esperado.get("tolerancia_absoluta", 0.0)
    fallos = []
    for v in esperado["valores"]:
        try:
            obtenido = extraer(respuesta, v["ruta"])
        except (KeyError, IndexError, TypeError):
            fallos.append(f"{v['ruta']}: no está en la respuesta")
            continue
        meta = v["esperado"]
        if isinstance(meta, (int, float)) and not isinstance(meta, bool):
            ok = isinstance(obtenido, (int, float)) and math.isclose(obtenido, meta, rel_tol=rel, abs_tol=abso)
        else:
            ok = obtenido == meta
        if not ok:
            fallos.append(f"{v['ruta']}: se esperaba {meta} ({v.get('calculo', '')}) y llegó {obtenido}")
    return fallos
