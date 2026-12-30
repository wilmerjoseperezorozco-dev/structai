"""Lote 15 (#1240, #274): máximo de la carga móvil entre puntos de la malla y avisos del modelo 3D."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.contrato_3d import _avisos_modelo, Elemento3DIn, PisoIn  # noqa: E402
from src.contrato_clasicos import SolicitudInfluencia, influencia_contrato  # noqa: E402

E1 = dict(E=2e8, A=0.01, I=1e-4)


def _viga(rq, puntos=4, ejes=((100, 0), (80, 2.7))):
    s = SolicitudInfluencia(nodos=[(0, 0), (5, 0), (13, 0)], elementos=[dict(i=0, j=1, **E1), dict(i=1, j=2, **E1)],
                            apoyos={0: (True, True, False), 1: (False, True, False), 2: (False, True, False)}, respuestas=[rq],
                            puntos_por_elemento=puntos, carga_movil=[dict(carga_kn=p, distancia_m=d) for p, d in ejes])
    return influencia_contrato(s).valor.lineas[0].carga_movil


@pytest.mark.parametrize("puntos", [4, 7, 20])
def test_el_maximo_no_depende_de_la_malla(puntos):
    m = _viga(dict(tipo="reaccion", nudo=1, gdl="uy"), puntos)
    assert m.maximo == pytest.approx(176.495534, abs=1e-5) and m.x_primer_eje_maximo_m == pytest.approx(7.395041, abs=1e-4)


def test_seccion_pegada_al_apoyo():
    assert _viga(dict(tipo="cortante", x_m=1e-8)).maximo > 0


NODOS = [(0, 0, 0), (6, 0, 0), (0, 0, 3), (6, 0, 3), (0, 4, 3), (6, 4, 3)]
MAT = dict(E=2e7, G=8e6, A=0.09, Iy=1e-3, Iz=1e-3, J=1e-3)


def _avisos(pares, dx=6.0, dy=4.0):
    piso = PisoIn(nombre="P1", nodos=[2, 3, 4, 5], x_cm=3.0, y_cm=2.0, altura_entrepiso_m=3.0, dim_x_m=dx, dim_y_m=dy, carga_vertical_kn=100.0,
                  fs_x_kn=1.0, fs_y_kn=1.0)
    return _avisos_modelo(NODOS, [Elemento3DIn(i=i, j=j, **MAT) for i, j in pares], [piso])


def test_elementos_repetidos_y_planta_que_no_cuadra():
    assert _avisos([(0, 2), (1, 3)]) == []
    assert "0 y 2" in _avisos([(0, 2), (1, 3), (2, 0)])[0]
    assert len(_avisos([(0, 2)], 60.0, 40.0)) == 2 and _avisos([(0, 2)], 8.0, 5.0) == []
