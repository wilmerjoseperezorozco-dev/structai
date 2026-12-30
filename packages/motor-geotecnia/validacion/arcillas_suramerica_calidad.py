"""Revisión POSTERIOR a la medida: ¿son de fiar las filas de Brasil sin estudio de origen? No cambia ningún veredicto.

Dos señales: valores que caen en una rejilla (puntos leídos de una gráfica impresa) y Cc mayor que e0.
Con Cc = e0, multiplicar por 10 la carga cerraría todos los vacíos: es raro. Resultado: la primera señal aparece y la segunda no.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from arcillas_suramerica import AQUI, SURAMERICA, _num, norm

PASO, TOLERANCIA = 1 / 236, 0.02          # tolerancia en fracción de paso: por azar cae dentro el 4 %


def parte_en_rejilla(valores, paso: float = PASO, tol: float = TOLERANCIA) -> float:
    r = [v / paso for v in valores]
    return sum(abs(x - round(x)) < tol for x in r) / len(r)


def resumen(pares: list[tuple[float, float]]) -> dict:
    return {"n": len(pares), "parte_en_rejilla": round(parte_en_rejilla([e for e, _ in pares]), 3),
            "parte_cc_mayor_que_e0": round(sum(c > e for e, c in pares) / len(pares), 3)}


def main() -> None:
    import openpyxl
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cc", type=Path, required=True)
    filas = openpyxl.load_workbook(ap.parse_args().cc, data_only=True, read_only=True)["CLAY_Cc_6"].iter_rows(min_row=2, values_only=True, max_col=12)
    g = defaultdict(list)
    for f in filas:
        pais, e0, cc = norm(f[1]), f[6], f[7]
        if not (pais and _num(e0) and _num(cc) and e0 >= 0.35 and cc > 0) or norm(f[9]) == "yes" or pais == "greece or usa":
            continue
        if pais == "brazil":
            g[f"{norm(f[2])} · {'sin' if f[0] is None else 'con'} origen"].append((e0, cc))
        elif pais not in SURAMERICA:
            g["resto del mundo"].append((e0, cc))
    d = {k: resumen(v) for k, v in sorted(g.items())}
    (AQUI / "arcillas_suramerica_calidad.json").write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(d, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
