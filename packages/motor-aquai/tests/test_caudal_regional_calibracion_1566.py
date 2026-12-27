"""#1566: el motor avisa que su calibración está en revisión, y las cifras del aviso salen de la tabla publicada."""
import csv
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src.caudal_regional import AbstencionCaudal, SolicitudCaudalRegional, caudal_regional  # noqa: E402
from contrato_motor.balance_hidrico import area_incompatible  # noqa: E402

TABLA = Path(__file__).resolve().parents[3] / "scripts" / "hidro" / "areas_incompatibles.csv"


@pytest.mark.parametrize("region", ["Andina", "Caribe", "Pacifica", "Orinoquia"])
def test_avisa_en_toda_region_con_estaciones(region):
    r = caudal_regional(SolicitudCaudalRegional(area_km2=100, region=region))
    assert any("Calibración en revisión: 48 de las 257" in a for a in r.advertencias)


def test_en_la_amazonia_se_sigue_absteniendo_con_su_motivo():
    with pytest.raises(AbstencionCaudal, match="Amazonía"):
        caudal_regional(SolicitudCaudalRegional(area_km2=100, region="Amazonia"))


def test_las_48_cuencas_salen_de_la_tabla():
    with open(TABLA, encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    malas = [r for r in filas if area_incompatible(float(r["q_medio_m3s"]), float(r["area_km2"]), float(r["lluvia_mm"]))]
    assert (len(filas), len(malas), sum(r["region"] == "Caribe" for r in malas)) == (257, 48, 35)
    assert {r["codigo"] for r in malas} == {r["codigo"] for r in filas if r["area_incompatible"] == "1"}


def test_contraste_con_camels_col():
    """9 de 12 señaladas tienen el área mal; la prueba deja pasar 12 que difieren más de un factor de 2."""
    with open(TABLA, encoding="utf-8") as f:
        malas = {r["codigo"] for r in csv.DictReader(f) if r["area_incompatible"] == "1"}
    with open(TABLA.with_name("contraste_camels_col.csv"), encoding="utf-8") as f:
        coc = {r["codigo"]: float(r["area_151_km2"]) / float(r["area_camels_col_km2"]) for r in csv.DictReader(f)}
    lejos = {c for c, x in coc.items() if not 0.5 <= x <= 2}
    assert (len(coc), len(coc.keys() & malas), len(lejos & malas), len(lejos - malas)) == (138, 12, 9, 12)
