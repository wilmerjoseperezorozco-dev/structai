"""Los ejemplos con que abre el diseñador web (#210) cumplen."""
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src import contrato_edificio_3d as ce  # noqa: E402

RAIZ = Path(__file__).resolve().parents[3]
PLANTILLAS = json.loads((RAIZ / "apps/web/src/data/plantillas_edificio.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("t", PLANTILLAS, ids=lambda t: t["id"])
def test_la_plantilla_cumple(t):
    p = t["proyecto"]
    v = ce.disenar_edificio_3d_contrato(ce.SolicitudDisenoEdificio3D(
        divipola=p["divipola"], grupo_uso=p["grupo_uso"], luces_x_m=p["luces_x_m"], luces_y_m=p["luces_y_m"],
        alturas_piso_m=[q["altura_m"] for q in p["pisos"]], columnas_mm=[q["columna_mm"] for q in p["pisos"]],
        vigas_mm=[[q["viga_b_mm"], q["viga_h_mm"]] for q in p["pisos"]], carga_muerta_kpa=p["carga_muerta_kpa"],
        carga_viva_kpa=p["carga_viva_kpa"], aa=p["aa"], av=p["av"], perfil_suelo=p["perfil_suelo"], capacidad=p["capacidad"],
        fc_mpa=p["fc_mpa"], viento={"v_m_s": p["viento_m_s"], "exposicion": "C"} if p["viento_m_s"] else None)).valor
    assert v.cumple, v.fallas
