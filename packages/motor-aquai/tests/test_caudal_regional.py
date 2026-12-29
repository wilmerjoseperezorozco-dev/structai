"""Caudal de tamizaje por caudal específico regional (B0 de #151), primer motor graduado (DVT → RVI)."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from src.caudal_regional import (COEFICIENTES, AbstencionCaudal, SolicitudCaudalRegional,  # noqa: E402
                                 caudal_regional)


def test_caso_literal_100_km2_t10():
    # q_10 = 0,42671 m³/s/km² (mediana de Q10/A en 257 estaciones); A = 100 km².
    r = caudal_regional(SolicitudCaudalRegional(area_km2=100, periodo_retorno_anios=10, region="Andina"))
    assert r.caudal_m3s == pytest.approx(42.671354, rel=1e-6)
    assert r.ic90_inferior_m3s == pytest.approx(42.671354 * math.exp(-1.708663), rel=1e-5)   # ≈ 7,73
    assert r.ic90_superior_m3s == pytest.approx(42.671354 * math.exp(3.231511), rel=1e-5)    # ≈ 1 081
    assert 7.7 < r.ic90_inferior_m3s < 7.8 and 1080 < r.ic90_superior_m3s < 1082
    assert r.factor_error_tipico_validacion == pytest.approx(1.806, abs=1e-3)
    assert r.uso == "tamizaje" and r.ecuacion == "Q_10 = 0.4267 · A"


def test_lineal_en_area_y_creciente_con_periodo():
    a = caudal_regional(SolicitudCaudalRegional(area_km2=50, region="Andina")).caudal_m3s
    b = caudal_regional(SolicitudCaudalRegional(area_km2=500, region="Andina")).caudal_m3s
    assert b == pytest.approx(10 * a)
    qs = [caudal_regional(SolicitudCaudalRegional(area_km2=200, periodo_retorno_anios=t, region="Pacifica")).caudal_m3s
          for t in (2, 5, 10, 25, 50)]
    assert qs == sorted(qs) and len(set(qs)) == 5


def test_fuera_del_rango_de_validez_se_rechaza():
    with pytest.raises(ValidationError):
        SolicitudCaudalRegional(area_km2=2, region="Andina")        # 0 cuencas calibradas < 5 km²
    with pytest.raises(ValidationError):
        SolicitudCaudalRegional(area_km2=30000, region="Andina")
    with pytest.raises(ValidationError):
        SolicitudCaudalRegional(area_km2=100, periodo_retorno_anios=100, region="Andina")


def test_amazonia_se_abstiene_con_la_regla_del_registro():
    with pytest.raises(AbstencionCaudal, match="Amazonía"):
        caudal_regional(SolicitudCaudalRegional(area_km2=100, region="Amazonia"))


def test_orinoquia_advierte_muestra_pequena_y_siempre_dice_tamizaje():
    r = caudal_regional(SolicitudCaudalRegional(area_km2=100, region="Orinoquia"))
    assert any("11 estaciones" in a for a in r.advertencias)
    assert any("no caudal de diseño" in a for a in r.advertencias)


def test_coeficientes_reproducibles_desde_archivos_versionados():
    import importlib.util
    from pathlib import Path
    script = Path(__file__).resolve().parents[3] / "scripts" / "hidro" / "caudal_especifico_b0.py"
    if not script.exists():
        pytest.skip("fuera del repositorio")
    spec = importlib.util.spec_from_file_location("b0", script)
    b0 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b0)
    import io
    from contextlib import redirect_stdout
    buf = io.StringIO()
    with redirect_stdout(buf):
        b0.main()
    for linea in buf.getvalue().strip().splitlines():
        t = int(linea.split(":")[0].split("=")[1])
        partes = dict(p.split("=") for p in linea.split(": ")[1].split())
        q, r5, r95 = COEFICIENTES[t][:3]
        assert float(partes["q"]) == pytest.approx(q, rel=1e-12)
        assert float(partes["r5"]) == pytest.approx(r5, rel=1e-12)
        assert float(partes["r95"]) == pytest.approx(r95, rel=1e-12)
