"""Caudal mínimo Q95 de tamizaje (#1568): caso a mano, abstenciones, límites físicos y constantes iguales a las congeladas."""
import importlib
import json
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402
from pydantic import ValidationError  # noqa: E402

m = importlib.import_module("src.caudal_minimo")   # el paquete exporta la función con el mismo nombre
from src.caudal_regional import AbstencionCaudal  # noqa: E402

MESES = [60, 80, 120, 210, 250, 180, 150, 160, 210, 260, 200, 100]      # suma 1 980; secos: 60, 80 y 100 → 80


def pedir(meses=MESES, **k):
    return m.caudal_minimo(m.SolicitudCaudalMinimo(**({"area_km2": 500, "lluvia_mensual_mm": meses, "region": "Andina", "se_seca": False, "regulacion_aguas_arriba": "no"} | k)))


def test_caso_a_mano():
    # ln Q = −13,396466 + 0,996515·6,214608 + 0,598275·7,590852 + 0,918012·4,382027 = 1,360434 → 3,8979 m³/s
    r = pedir()
    assert (r.lluvia_anual_mm, r.lluvia_tres_meses_secos_mm, r.meses_secos) == (1980, 80, [1, 2, 12])
    assert r.q95_m3s == pytest.approx(3.8979, rel=1e-3)
    assert r.ic90_inferior_m3s == pytest.approx(3.8979 / 4.98292, rel=1e-3) and r.ic90_superior_m3s == pytest.approx(3.8979 * 2.25879, rel=1e-3)
    assert r.q95_l_s_km2 == pytest.approx(7.796, rel=1e-3) and r.clase_estiaje == "humedo" and not r.en_borde_dominio


def test_siempre_dice_que_no_reemplaza_a_la_autoridad_ni_al_aforo():
    for region in m.COMPROBACION_POR_REGION:
        a = pedir(region=region).advertencias[0]
        assert "No es el caudal ambiental" in a and "no reemplaza el aforo" in a and "autoridad ambiental" in a
    assert pedir().estado_evidencia == "CANDIDATA" and pedir().uso == "tamizaje"


def test_se_abstiene_si_el_rio_se_seca():
    with pytest.raises(AbstencionCaudal, match="DVT-QMIN-H1"):
        pedir(se_seca=True)


@pytest.mark.parametrize("falta", ["area_km2", "lluvia_mensual_mm", "region", "se_seca", "regulacion_aguas_arriba"])
def test_sin_un_dato_no_hay_caudal(falta):
    d = {"area_km2": 500, "lluvia_mensual_mm": MESES, "region": "Andina", "se_seca": False, "regulacion_aguas_arriba": "no"}
    del d[falta]
    with pytest.raises(ValidationError):
        m.SolicitudCaudalMinimo(**d)


@pytest.mark.parametrize("cambio", [{"area_km2": 10}, {"area_km2": 20000}, {"meses": MESES[:11]}, {"meses": [v / 30 for v in MESES]}, {"meses": [5, 5, 5] + [200] * 9},
                                    {"meses": [-1] + MESES[1:]}, {"meses": [math.nan] + MESES[1:]}, {"area_km2": math.inf}])
def test_fuera_de_rango_se_rechaza(cambio):            # incluye lluvia dada en mm por día
    with pytest.raises(ValidationError):
        pedir(**cambio)


def test_borde_de_los_50_mm_avisa():
    seco, humedo = pedir([49.9] * 3 + [180] * 9), pedir([50.1] * 3 + [180] * 9)
    assert (seco.clase_estiaje, humedo.clase_estiaje) == ("seco", "humedo") and seco.en_borde_dominio and humedo.en_borde_dominio
    assert seco.q95_m3s == pytest.approx(humedo.q95_m3s, rel=0.01) and seco.ic90_superior_m3s > 1.8 * humedo.ic90_superior_m3s
    assert not pedir([60] * 3 + [180] * 9).en_borde_dominio


def test_nunca_sale_mas_agua_que_la_que_llueve():
    r = pedir([606] * 12, region="Pacifica")
    assert r.limite_superior_recortado and r.ic90_superior_m3s * m.MM_ANIO / 500 == pytest.approx(r.lluvia_anual_mm)
    assert r.ic90_inferior_m3s < r.q95_m3s < r.ic90_superior_m3s


def test_avisa_regulacion_y_region_poco_comprobada():
    t = " ".join(pedir(regulacion_aguas_arriba="desconocida", region="Orinoquia").advertencias)
    assert "embalses" in t and "11 estaciones" in t
    assert not any("embalses" in a for a in pedir().advertencias)


def test_constantes_iguales_a_las_congeladas_y_a_la_comprobacion():
    h = Path(__file__).resolve().parents[3] / "scripts" / "hidro"
    if not h.exists():
        pytest.skip("fuera del repositorio")
    k, r = (json.loads((h / n).read_text(encoding="utf-8")) for n in ("caudal_minimo_constantes.json", "caudal_minimo_resultados.json"))
    assert list(m.COEFICIENTES) == k["seca"]["coeficientes"] and {c: list(v) for c, v in m.LIMITES.items()} == k["seca"]["limites"]
    assert [list(v) for v in (m.AREA_KM2, m.LLUVIA_ANUAL_MM, m.LLUVIA_SECA_MM)] == list(k["dominio"].values())
    assert (m.COBERTURA, list(m.COBERTURA_IC95), m.N_COMPROBACION) == (r["total"]["cobertura"], r["total"]["ic95"], r["total"]["n"])
    assert m.COMPROBACION_POR_REGION == {g: r["grupos"][g]["n"] for g in m.COMPROBACION_POR_REGION} and m.FACTOR_TIPICO == r["factor_tipico"] and m.FALLA_POR_ABAJO == r["falla_por_abajo"]
