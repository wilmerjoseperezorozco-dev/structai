"""V2 del preregistro F2c (#1203): TxDOT 5-5253-01-1, Ej. 4, Fig. 8.8 (PDF p. 237). Ver validacion/f2c_txdot_ej4.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from validacion.f2c_txdot_ej4 import PUBLICADO_K, REAC_K, minimos_cuadrados, modelo  # noqa: E402
from src.puntal_tensor_3d import verificar_3d  # noqa: E402


def test_preregistrada_el_verificador_se_abstiene_porque_no_es_isostatica():
    for r in (("z",), ("x", "y", "z")):
        res = verificar_3d(modelo(r))
        assert res.estado == "ABSTENCION" and "isostática" in res.motivo_abstencion


def test_exploratoria_equilibrio_unico_reproduce_la_fig_8_8_al_2_por_ciento():
    x, rango, n, resid = minimos_cuadrados()
    assert rango == n and resid < 1e-6
    for k, v in PUBLICADO_K.items():
        assert abs(x[k] - v) <= 0.02 * abs(v), k
    for nodo, v in REAC_K.items():
        assert abs(x["R" + nodo] - v) <= 0.02 * v
