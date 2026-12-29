"""Escribe packages/structai/factores_precios_2018.json con los factores del DANE y lo medido en evaluar.py."""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from indices import RAIZ, factor_insumo  # noqa: E402

SALIDA = RAIZ / "packages" / "structai" / "factores_precios_2018.json"
NIVEL, RANGO = 1.273, 1.48                 # evaluar.py, conjunto B (19 parejas, 12 familias)
CLAVES = ("Total", "Materiales", "Mano de obra", "Equipo", "Acero corrugado", "Malla", "Alambre", "Concreto común", "Elementos metálicos",
          "Formaleta y accesorios")


def contenido() -> dict:
    return {"desde": "2018-12", "hasta": "2026-10", "fuente": "DANE: ICCV 2018-2021 encadenado con ICOCED 2021-2026",
            "nivel": NIVEL, "rango": RANGO, "indices": {k: round(factor_insumo(k), 4) for k in CLAVES}}


if __name__ == "__main__":
    SALIDA.write_text(json.dumps(contenido(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
