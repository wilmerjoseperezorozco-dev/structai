"""Factor para llevar un precio de dic-2018 a 2026 con los índices del DANE: ICCV 2018-2021 encadenado con ICOCED.

Lo usan `evaluar.py` y `generar.py`; la API lee solo el resultado, `packages/structai/factores_precios_2018.json`.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
RUTA_INDICES = RAIZ / "scripts" / "precios" / "actualizacion_2018" / "indices_dane.json"
RUTA_ICOCED = RAIZ / "data" / "precios_elementos" / "icoced_series_clave.json"
ANIOS_ICCV = ("2019", "2020", "2021")


@lru_cache(maxsize=1)
def _datos() -> tuple[dict, dict]:
    return (json.loads(RUTA_INDICES.read_text(encoding="utf-8")),
            json.loads(RUTA_ICOCED.read_text(encoding="utf-8"))["series"]["Barranquilla AM"])


def _producto(variaciones) -> float:
    return math.prod(1 + v / 100 for v in variaciones)


def factor_grupo(grupo: str) -> float:
    """Factor nacional dic-2018 a oct-2026 de un grupo de costos."""
    d, _ = _datos()
    if grupo not in d["grupos"]:
        raise ValueError(f"sin índice del DANE para el grupo {grupo!r}")
    return _producto(d["grupos"][grupo].values())


def factor_insumo(clave: str) -> float:
    """Factor de un insumo con serie propia en Barranquilla (hasta el último mes de la serie); si no la hay, el de su grupo."""
    d, series = _datos()
    if clave in d["grupos"]:
        return factor_grupo(clave)
    serie = series.get(d["serie_icoced_barranquilla"].get(clave, clave))
    if serie is None:
        raise ValueError(f"sin serie del DANE para {clave!r}")
    propias = d["insumos_iccv"].get(clave, {})
    iccv = _producto(propias.get(a, d["grupos"]["Materiales"][a]) for a in ANIOS_ICCV)
    return iccv * serie[max(serie)] / 100
