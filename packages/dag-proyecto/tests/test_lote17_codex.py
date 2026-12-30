"""Lote 17 (#150): el análisis usa las rigideces del diseño y avisa si los concretos no coinciden."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dag_proyecto import Orquestador, motores  # noqa: E402
from dag_proyecto.motores import SolicitudProyectoEstructural, nodos_estructurales  # noqa: E402
from tests.test_motores_reales import PROYECTO  # noqa: E402


def _corre(**k):
    return Orquestador(nodos_estructurales(), norma_version="NSR-10").ejecutar({**PROYECTO, **k})


@pytest.fixture(scope="module")
def base():
    return _corre()


def test_inercias_agrietadas_y_reacciones_sin_e(base):
    a = base["analisis"].resultado
    assert any("0.7·Ig" in s and "0.35·Ig" in s for s in a["supuestos"])
    otro = _corre(E_mpa=30000.0)["analisis"].resultado
    assert otro["valor"]["reaccion_base_max_kn"]["D"] == pytest.approx(a["valor"]["reaccion_base_max_kn"]["D"], rel=1e-9)
    assert any("E_mpa" in x for x in otro["advertencias"]) and not any("E_mpa" in x for x in a["advertencias"])


def test_otro_concreto_en_la_zapata_se_avisa(base):
    aviso = "dos concretos"
    assert not any(aviso in x for x in base["zapata"].resultado["advertencias"])
    assert any(aviso in x for x in _corre(fc_mpa=28.0)["zapata"].resultado["advertencias"])


def test_el_codigo_dane_llega_al_diseno():
    assert "codigo_dane" in SolicitudProyectoEstructural.model_fields and "codigo_dane" in motores._CAMPOS_ORQUESTADOR
    v = _corre(municipio=None, departamento=None, codigo_dane="66001")["orquestador"].resultado["valor"]
    assert v["c_mm"] > 0
