"""Ordena en local dos bases abiertas de suelos (#118, #136): una tabla por base y una ficha con origen y unidades.

Uso: python scripts/datos/ordenar_suelos_campo.py <carpeta_descargas> <carpeta_destino>
No descarga nada ni versiona los datos: solo reescribe lo ya descargado con nombres y unidades explícitos.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

ARCILLAS = ["n", "ocr", "sigma_p_pa", "ip_pct", "e0", "w_pct", "sigma_v0_pa", "ll_pct", "lp_pct", "il", "sitio", "referencia"]
RANGOS = {"ocr": (0.1, 200), "sigma_p_pa": (0, 200), "ip_pct": (0, 500), "e0": (0.1, 20), "w_pct": (1, 800),
          "sigma_v0_pa": (0, 200), "ll_pct": (5, 800), "lp_pct": (1, 300), "il": (-2, 20)}


def fuera_de_rango(fila: dict) -> list[str]:
    """Columnas vacías, no numéricas o fuera del rango físico amplio. Se informan; no se corrigen."""
    return [k for k, (a, b) in RANGOS.items() if not isinstance(fila[k], (int, float)) or isinstance(fila[k], bool) or not a < fila[k] <= b]


def main(origen: Path, destino: Path) -> None:
    import openpyxl
    destino.mkdir(parents=True, exist_ok=True)
    x = origen / "arcillas" / "arcillas_preconsolidacion.xlsx"
    filas = [dict(zip(ARCILLAS, r)) for r in openpyxl.load_workbook(x, read_only=True, data_only=True)["Database"].iter_rows(values_only=True)
             if isinstance(r[0], (int, float))]
    malas = {str(f["n"]): m for f in filas if (m := fuera_de_rango(f))}
    buenas = [f for f in filas if str(f["n"]) not in malas]
    with (destino / "arcillas.csv").open("w", encoding="utf-8", newline="") as s:
        w = csv.DictWriter(s, ARCILLAS)
        w.writeheader()
        w.writerows(buenas)
    p = origen / "spt_brasil" / "Data_with_soil_type.csv"
    (destino / "pilotes_brasil.csv").write_bytes(p.read_bytes())
    ficha = {"arcillas.csv": {"fuente": "Kootahi (2026), doi:10.5281/zenodo.22763430", "licencia": "CC BY 4.0", "filas": len(buenas),
                              "sha256_origen": hashlib.sha256(x.read_bytes()).hexdigest(), "fuera_de_rango": malas,
                              "unidades": "esfuerzos divididos por Pa ≈ 100 kPa; límites y humedad en %"},
             "pilotes_brasil.csv": {"fuente": "Gomes (2022), doi:10.5281/zenodo.6600964", "licencia": "CC BY 4.0",
                                    "sha256_origen": hashlib.sha256(p.read_bytes()).hexdigest(),
                                    "unidades": "L en m, D en cm, capacidades en kN",
                                    "no_trae": ["nivel freático", "peso unitario", "energía del SPT", "Su", "sitio", "tipo de pilote por fila"]}}
    (destino / "ficha.json").write_text(json.dumps(ficha, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(ficha, ensure_ascii=False, indent=1)[:2500])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(Path(sys.argv[1]), Path(sys.argv[2]))
