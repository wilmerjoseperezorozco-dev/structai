"""Sin cierre no hay coordenadas compensadas (#704): salen como preliminares y con la prohibición de replantear."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.contrato_api import SolicitudPoligonal, poligonal_cerrada  # noqa: E402
from src.schemas_salida import SalidaPoligonal  # noqa: E402

L = 100.0                          # cuadrado de 100 m; perímetro 400 m


def _correr(delta_angulo_seg=0.0, delta_dist=0.0, orden="topografico"):
    v = [dict(id=f"V{i}", angulo_interior_deg=90.0, distancia_al_siguiente_m=L) for i in range(4)]
    v[1]["angulo_interior_deg"] += delta_angulo_seg / 3600
    v[2]["distancia_al_siguiente_m"] += delta_dist
    return poligonal_cerrada(SolicitudPoligonal(vertices=v, azimut_inicial_deg=0.0, norte_inicial_m=0.0, este_inicial_m=0.0, orden=orden, metodo="bowditch"))


def _limites():
    r = _correr()
    return r["cierre_angular"].valor["tolerancia_seg"], 4 * L / r["cierre_lineal"].valor["precision_requerida_1_en"]


@pytest.mark.parametrize("k_ang, k_lin, cierra", [(0, 0, True), (0, 0.98, True), (0, 1.02, False), (3, 0, False), (3, 3, False)])
def test_solo_un_cierre_que_cumple_da_coordenadas_compensadas(k_ang, k_lin, cierra):
    tol_seg, tol_m = _limites()
    r = _correr(k_ang * tol_seg, k_lin * tol_m)
    cumple = r["cierre_angular"].valor["cumple"] and r["cierre_lineal"].valor["cumple"]
    assert cumple is cierra
    assert ("coordenadas_compensadas" in r) is cierra and ("coordenadas_preliminares" in r) is not cierra
    if not cierra:
        c = r["coordenadas_preliminares"]
        assert c.en_borde_dominio and "NO USAR PARA REPLANTEO" in c.advertencias[0] and len(c.valor) == 4
    SalidaPoligonal(**{k: v.model_dump() for k, v in r.items()})


def test_el_borde_angular():
    tol, _ = _limites()
    assert _correr(0.0)["cierre_angular"].valor["cumple"] and not _correr(1.05 * tol)["cierre_angular"].valor["cumple"]
    assert math.isfinite(tol) and tol > 0
