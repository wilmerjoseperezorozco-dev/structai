"""El redondeo es para el informe, no para el veredicto (#790, #559)."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import lab_suelos as ls  # noqa: E402


def test_uscs_no_sube_a_bien_gradada_por_redondeo():
    d60 = 3.996
    c = ls.ClasificadorUSCS()
    malo = c.clasificar(2, 30, 1.0, math.sqrt(2 * d60), d60, None, None)
    bien = c.clasificar(2, 30, 1.0, math.sqrt(8.0), 4.0, None, None)
    assert (malo["simbolo_uscs"], malo["cu"], bien["simbolo_uscs"]) == ("GP", 4.0, "GW")


def _proctor(puntos):
    return ls.EnsayoProctor(id_muestra="p", tipo="MODIFICADO", puntos=puntos)


def test_proctor_decide_sin_redondear():
    p = _proctor([(8.0, 1.96), (10.0, 2.0), (12.0, 1.96)])                 # vértice exacto: 10 % y 2,000 g/cm³
    assert p.optimo["rdmax_gcm3"] == 2.0
    corto, justo = p.verificar_compactacion(1.8992, 95.0), p.verificar_compactacion(1.9, 95.0)
    assert corto["cumple"] is False and corto["compactacion_pct"] == 94.96 and "0.04" in corto["veredicto"]
    assert justo["cumple"] is True


def test_modulo_de_finura_exige_los_siete_tamices():
    todos = [(9.5, 100), (4.75, 97), (2.36, 85), (1.18, 65), (0.6, 45), (0.3, 20), (0.15, 5)]
    g = lambda t: ls.GranulometriaAgregado(id_muestra="a", tamices=t).modulo_finura  # noqa: E731
    assert g(todos) == 2.83
    assert g([t for t in todos if t[0] not in (0.3, 0.15)]) is None         # sumaba 1,75 de menos sin avisar
    assert g([(4.75, 100), *todos[2:]]) == 2.8                                # el de 9,5 se deduce: el de 4,75 ya pasa 100 %
