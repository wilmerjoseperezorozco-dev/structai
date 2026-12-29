"""Teoría E, prueba E4 (#642): ¿R_piso decide en plantas irregulares cuando hay al menos dos líneas de muros por dirección?

Prerregistro: validacion/PRERREGISTRO_TEORIA_E4.md (publicado antes de generar estos edificios).
La hipótesis salió del exploratorio de E3 (sin los muros asimétricos, AUC 0,938); E4 la prueba con edificios nuevos:
otra malla de N, L, ny y t, y una disposición nueva (extremos desplazados hacia adentro).
Reutiliza sin cambios el modelo, la regla general de R_piso y los criterios de E3 (`teoria_e3_irregular`).

Uso:  python -I validacion/teoria_e4_dos_lineas.py          -> teoria_e4_resultados.json
"""
from __future__ import annotations

import itertools
import json
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI))

import he5b_muros_607 as hm  # noqa: E402
import teoria_e3_irregular as e3  # noqa: E402

SALIDA = AQUI / "teoria_e4_resultados.json"
FORMAS = ("rectangular", "L")
DISPOSICIONES = ("extremos", "nucleo", "nucleo_excentrico", "extremos_desplazados")
ABERTURA = (False, True)
MALLA = {"N": (5, 10), "L": (5.5, 7.0), "NY": (5, 7), "t": (0.07, 0.11)}
_muros_e3 = e3.muros_irr


def muros_e4(disp: str, L: float, ny: int):
    """Disposición nueva: muros en Y en x = 0 y x = 2L (no en el borde opuesto) y muros en X en y = 0 y y = (ny − 1)L."""
    if disp == "extremos_desplazados":
        j = (ny - 2) // 2
        return [("x", (L, 0.0), (2 * L, 0.0)), ("x", (L, (ny - 1) * L), (2 * L, (ny - 1) * L)),
                ("y", (0.0, j * L), (0.0, (j + 1) * L)), ("y", (2 * L, j * L), (2 * L, (j + 1) * L))]
    return _muros_e3(disp, L, ny)


e3.muros_irr = muros_e4


def lineas(muros, d: str) -> int:
    eje = 1 if d == "x" else 0
    return len({round((a[eje] + b[eje]) / 2, 6) for dd, a, b in muros if dd == d})


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    aj = json.loads((AQUI / "teoria_e3_ajuste.json").read_text(encoding="utf-8"))
    gp = hm._geopot()
    t0 = time.time()
    todos = [e3.evaluar(gp, s, fo, d, ab, *v) for s, fo, d, ab, v in
             itertools.product(hm.SISTEMAS, FORMAS, DISPOSICIONES, ABERTURA, itertools.product(*MALLA.values()))]
    irregulares = [f for f in todos if f["forma"] == "L" or f["abertura"]]
    control = [f for f in todos if not (f["forma"] == "L" or f["abertura"])]
    res = {"prerregistro": "validacion/PRERREGISTRO_TEORIA_E4.md", "R_estrella": aj["R_estrella"],
           "segundos": round(time.time() - t0),
           "principal_irregulares": e3.criterios(irregulares, aj["R_estrella"]),
           "control_regulares_descriptivo": e3.criterios(control, aj["R_estrella"]),
           "edificios": todos}
    SALIDA.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "edificios"}, ensure_ascii=False, indent=1, default=float))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
