"""B.2.4.2: con poca carga viva gobierna 1,4D (#150)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "contrato-motor"))

import pytest

from types import SimpleNamespace

from dag_proyecto import motores


@pytest.mark.parametrize("d,l,esperado", [(500.0, 0.0, 700.0), (500.0, 62.5, 700.0), (500.0, 200.0, 920.0)])
def test_pu_es_la_mayor_combinacion_gravitacional(d, l, esperado):
    ent = {"orquestador": SimpleNamespace(resultado={"valor": {"c_mm": 400.0}}),
           "analisis": SimpleNamespace(resultado={"valor": {"reaccion_base_max_kn": {"D": d, "L": l}}})}
    p = dict(fc_mpa=21.0, fy_mpa=420.0, q_adm_kpa=250.0, profundidad_desplante_m=1.5, peso_unitario_relleno_kn_m3=17.0,
             asentamiento_max_mm=25.0, ks_kn_m3=None)
    p = {k: p[k] for k in motores._CAMPOS_ZAPATA} | {"calidad_concreto": "3000"}
    assert motores._zapata_fn(p, ent).valor["P_u_kn"] == pytest.approx(esperado)
