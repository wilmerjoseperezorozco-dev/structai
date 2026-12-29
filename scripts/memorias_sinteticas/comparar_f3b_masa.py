"""#307: F3b con el motor actual frente a la F3b de noviembre de 2026, pareada por edificio.

Uso:  python scripts/memorias_sinteticas/comparar_f3b_masa.py
Salida: data/memorias_sinteticas/f3b_masa2026/comparacion.json
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import confiabilidad_f3b as f3b  # noqa: E402

DATOS = f3b.RAIZ / "data" / "memorias_sinteticas"
MOTIVOS = (("deriva", r"^Deriva"), ("gancho en nudo exterior", r"^Nudos exteriores.*gancho"), ("refuerzo de columna", r"^Columnas .*ningún refuerzo"),
           ("refuerzo de viga", r"^Vigas "), ("nudo", r"^Nudos"))


def motivo(texto: str) -> str:
    return next((n for n, patron in MOTIVOS if re.search(patron, texto)), "otro")


def comparar(antes: list[dict], ahora: list[dict]) -> dict:
    """Los que ya no cumplen se describen con su β anterior: así se ve si el grupo que queda está sesgado."""
    a = {r["id"]: r for r in antes if r["estado"] == "ok"}
    ok = [r for r in ahora if r["estado"] == "ok" and r["id"] in a]
    no = [r for r in ahora if r["estado"] != "ok" and r["id"] in a]
    out = {"n": len(ahora), "cumplen_en_ambas": len(ok), "ya_no_cumplen": len(no),
           "ya_no_cumplen_por_zona": {z: [sum(r["zona"] == z for r in no), sum(r["zona"] == z for r in ahora)] for z in ("baja", "intermedia", "alta")},
           "primer_motivo": dict(Counter(motivo(r["motivo"]) for r in no).most_common()), "variantes": {}}
    for v in f3b.VARIANTES:
        k = f"beta_{v}"
        x, y = np.array([a[r["id"]][k] for r in ok]), np.array([r[k] for r in ok])
        d = y - x
        out["variantes"][v] = {
            "mediana_antes": float(np.median(x)), "mediana_ahora": float(np.median(y)), "menor_3_8_antes": float((x < 3.8).mean()),
            "menor_3_8_ahora": float((y < 3.8).mean()), "mediana_cambio": float(np.median(d)),
            "p5_p95_cambio": [float(q) for q in np.percentile(d, (5, 95))], "sin_cambio_0_05": float((abs(d) <= 0.05).mean()),
            "mediana_antes_de_los_que_ya_no_cumplen": float(np.median([a[r["id"]][k] for r in no])) if no else None}
    return out


if __name__ == "__main__":
    r = comparar(f3b._leer(DATOS / "f3b" / "beta_por_edificio.csv"), f3b._leer(DATOS / "f3b_masa2026" / "beta_por_edificio.csv"))
    (DATOS / "f3b_masa2026" / "comparacion.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(r, ensure_ascii=False, indent=1))
