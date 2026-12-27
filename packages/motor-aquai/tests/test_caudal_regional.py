"""Caudal de tamizaje por área y lluvia (versión 2, #1562)."""
import csv
import itertools
import json
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from src.caudal_regional import (AREA_MAX_KM2, AREA_MIN_KM2, COEFICIENTES, ESTACIONES_POR_REGION, LLUVIA_MAX_MM,  # noqa: E402
                                 LLUVIA_MIN_MM, N_ESTACIONES, AbstencionCaudal, SolicitudCaudalRegional, caudal_regional)

HIDRO = Path(__file__).resolve().parents[3] / "scripts" / "hidro"
repositorio = pytest.mark.skipif(not HIDRO.exists(), reason="fuera del repositorio")


def pedir(**kw):
    return caudal_regional(SolicitudCaudalRegional(**{"area_km2": 100, "lluvia_media_anual_mm": 2000, "region": "Andina", **kw}))


def test_caso_a_mano_100_km2_2000_mm_t10():
    # ln Q = −6,24473 + 0,64811·ln 100 + 1,016202·ln 2000 = −6,24473 + 2,98465 + 7,72405 = 4,46397 → Q = 86,83 m³/s
    r = pedir()
    assert r.caudal_m3s == pytest.approx(86.83, abs=0.02)
    assert r.ic90_inferior_m3s == pytest.approx(86.83 * 0.32281, abs=0.02) and r.ic90_superior_m3s == pytest.approx(86.83 * 2.8801, abs=0.06)
    assert r.caudal_especifico_m3s_km2 == pytest.approx(0.8683, abs=2e-4)
    assert r.uso == "tamizaje" and any("no caudal de diseño" in a for a in r.advertencias)


def test_crece_con_area_lluvia_y_periodo_o_se_abstiene():
    """En toda la malla del rango: nunca un caudal menor para un periodo de retorno mayor."""
    n_abst = 0
    for i, j in itertools.product(range(13), repeat=2):
        A, P = AREA_MIN_KM2 * (AREA_MAX_KM2 / AREA_MIN_KM2) ** (i / 12), LLUVIA_MIN_MM + (LLUVIA_MAX_MM - LLUVIA_MIN_MM) * j / 12
        A = min(A, AREA_MAX_KM2)
        try:
            qs = [pedir(area_km2=A, lluvia_media_anual_mm=P, periodo_retorno_anios=T).caudal_m3s for T in (2, 5, 10, 25, 50)]
        except AbstencionCaudal as e:
            assert "periodo de retorno mayor" in str(e)
            n_abst += 1
            continue
        assert all(x < y for x, y in zip(qs, qs[1:]))
    assert 0 < n_abst < 30
    assert pedir(area_km2=200).caudal_m3s > pedir().caudal_m3s < pedir(lluvia_media_anual_mm=2500).caudal_m3s


def test_se_abstiene_igual_en_los_cinco_periodos_cuando_las_curvas_se_cruzan():
    for T in COEFICIENTES:
        with pytest.raises(AbstencionCaudal, match="periodo de retorno mayor"):
            pedir(area_km2=10_000, lluvia_media_anual_mm=6000, periodo_retorno_anios=T)


@pytest.mark.parametrize("cambio", [{"area_km2": 5}, {"area_km2": 20_000}, {"lluvia_media_anual_mm": 700}, {"lluvia_media_anual_mm": 9000},
                                    {"periodo_retorno_anios": 100}, {"caudal_medio_m3s": 0}, {"factor": 2}])
def test_fuera_del_rango_de_validez_se_rechaza(cambio):
    with pytest.raises(ValidationError):
        pedir(**cambio)


def test_sin_lluvia_no_calcula():
    with pytest.raises(ValidationError):
        SolicitudCaudalRegional(area_km2=100, region="Andina")


def test_amazonia_se_abstiene_con_la_regla_del_registro():
    with pytest.raises(AbstencionCaudal, match="Amazonía.*20 estaciones"):
        pedir(region="Amazonia")


def test_caudal_medio_detecta_rio_sin_agua_y_agua_de_mas():
    # 100 km² con 2000 mm son 6,338 m³/s si saliera toda la lluvia.
    with pytest.raises(AbstencionCaudal, match="solo el 19 %"):
        pedir(caudal_medio_m3s=0.19 * 6.338)
    with pytest.raises(AbstencionCaudal, match="más de la que cae"):
        pedir(caudal_medio_m3s=1.21 * 6.338)
    con, sin = pedir(caudal_medio_m3s=0.5 * 6.338), pedir()
    assert con.caudal_m3s == sin.caudal_m3s                                        # solo comprueba, no cambia el valor
    assert con.fraccion_lluvia_que_sale == pytest.approx(0.5, abs=1e-3) and sin.fraccion_lluvia_que_sale is None
    assert any("6 de 20" in a for a in sin.advertencias) and not any("6 de 20" in a for a in con.advertencias)


def test_orinoquia_advierte_muestra_pequena():
    assert any("27 de 32" in a for a in pedir(region="Orinoquia").advertencias)


def _leer(nombre):
    with open(HIDRO / nombre, encoding="utf-8") as f:
        return list(csv.DictReader(f))


@repositorio
def test_coeficientes_reproducibles_desde_archivos_versionados():
    """Vuelve a ajustar por ecuaciones normales con los archivos del repositorio, sin usar el código que los produjo."""
    clase = {r["codigo"]: r for r in _leer("revision_area_estaciones.csv") if r["clase"] not in ("area_ajena", "dudosa")}
    cuenca = {r["codigo"]: r for a in ("cuencas_nacionales.csv", "cuencas_sin_usar.csv") for r in _leer(a) if r["codigo"] in clase}
    viejas = {e["codigo"]: e["q_gev"] for e in json.loads((HIDRO.parent / "satelite" / "frecuencia_crecientes_ideam.json").read_text(encoding="utf-8"))}
    nuevas = {r["codigo"]: r for r in _leer("crecientes_estaciones_nuevas.csv")}
    assert len(clase) == N_ESTACIONES and {r: sum(c["region"] == r for c in clase.values()) for r in ESTACIONES_POR_REGION} == ESTACIONES_POR_REGION
    areas, lluvias = ([float(cuenca[k][c]) for k in clase] for c in ("area_km2", "lluvia_mm"))
    assert (min(areas), max(areas), min(lluvias), max(lluvias)) == (AREA_MIN_KM2, AREA_MAX_KM2, LLUVIA_MIN_MM, LLUVIA_MAX_MM)
    for T, coef in COEFICIENTES.items():
        X = [(1.0, math.log(a), math.log(p)) for a, p in zip(areas, lluvias)]
        y = [math.log(float(nuevas[k][f"q{T}"] if clase[k]["conjunto"] == "nueva" else viejas[k][str(T)])) for k in clase]
        res = [v - sum(c * x for c, x in zip(coef, f)) for v, f in zip(y, X)]
        # En el mínimo de los cuadrados el residuo es perpendicular a cada columna.
        assert all(abs(sum(r * f[j] for r, f in zip(res, X))) < 1e-6 for j in range(3))


@repositorio
def test_intervalo_y_metricas_son_los_del_informe():
    R = json.loads((HIDRO / "reajuste_470_resultados.json").read_text(encoding="utf-8"))["principal"]
    for T, c in COEFICIENTES.items():
        a = R[str(T)]
        assert c == (*a["coef"], a["factor_inferior"], a["factor_superior"], a["factor_tipico"]["M1"], a["cobertura_M1"]["cobertura"])
