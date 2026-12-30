"""Lote 13: flecha dentro del tramo (#1240), modelo 3D (#274, #1245) y muros (#642)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "contrato-motor"))

import pytest

from src.contrato_3d import SolicitudEdificio3D, edificio_3d_fhe_contrato
from src.contrato_api import SolicitudPortico, resolver_portico_contrato
from src.diafragma_r_piso import MuroIn, SolicitudRPiso
from src.portico import Elemento, Nodo, Portico

EMP = (True,) * 6


def test_flecha_maxima_dentro_del_tramo():
    r = resolver_portico_contrato(SolicitudPortico(
        nodos=[(0, 0), (10, 0)], elementos=[dict(i=0, j=1, E=2e8, A=0.01, I=1e-4)],
        apoyos={0: (True, True, False), 1: (False, True, False)}, casos=[dict(nombre="w", uniformes={0: 10.0})]))
    caso = r.valor.casos["w"]
    assert caso.flecha_max_m == pytest.approx(5 * 10 * 10**4 / (384 * 2e8 * 1e-4), rel=1e-9)      # 0,0651 m, en el centro
    assert caso.momento_max_knm == pytest.approx(125.0, rel=1e-9)


@pytest.mark.parametrize("k", [-1, 2])
def test_apoyo_en_nodo_inexistente(k):
    with pytest.raises(ValueError, match="inexistentes"):
        Portico([Nodo(0, 0), Nodo(5, 0)], [Elemento(0, 1, 2e8, 0.01, 1e-4)], {0: (True, True, True), k: (True, True, True)})


def _edificio(cotas=(3.0, 6.0), alturas=(3.0, 3.0), bases=(0.0,) * 4, fx=50.0, fy=50.0, orden=(0, 1), nodo=None):
    xy = [(0, 0), (6, 0), (0, 5), (6, 5)]
    nodos = [(x, y, z) for (x, y), z in zip(xy, bases)] + [(x, y, z) for z in cotas for x, y in xy]
    barra = dict(E=2e7, G=8e6, A=0.16, Iy=2e-3, Iz=2e-3, J=3e-3)
    els = [dict(i=k + 4 * p, j=k + 4 * (p + 1), **barra) for p in range(2) for k in range(4)]
    els += [dict(i=a + 4 * p, j=b + 4 * p, **barra) for p in (1, 2) for a, b in ((0, 1), (2, 3), (0, 2), (1, 3))]
    pisos = [dict(nombre=f"P{i + 1}", nodos=[4 * (i + 1) + k for k in range(4)], x_cm=3.0, y_cm=2.5, altura_entrepiso_m=alturas[i],
                  dim_x_m=6.0, dim_y_m=5.0, carga_vertical_kn=300.0, fs_x_kn=fx, fs_y_kn=fy) for i in range(2)]
    if nodo is not None:
        pisos[0]["nodos"][0] = nodo
    return SolicitudEdificio3D(nodos=nodos, elementos=els, apoyos={k: EMP for k in range(4)}, pisos=[pisos[i] for i in orden],
                               sistema_deriva="general", secciones_fisuradas=False)


def test_edificio_coherente_y_con_bases_escalonadas():
    assert edificio_3d_fhe_contrato(_edificio()).valor["derivas"]
    _edificio(bases=(0.0, 0.0, -1.0, -1.0))
    _edificio(bases=(0.0, 0.0, -1.0, -1.0), alturas=(4.0, 3.0))


@pytest.mark.parametrize("kw,texto", [(dict(alturas=(3.0, 6.0)), "coincide"), (dict(alturas=(30.0, 3.0)), "coincide"),
                                      (dict(orden=(1, 0)), "abajo hacia arriba"), (dict(nodo=-1), "inexistentes"),
                                      (dict(nodo=99), "inexistentes")])
def test_edificio_incoherente_se_rechaza(kw, texto):
    with pytest.raises(ValueError, match=texto):
        _edificio(**kw)


@pytest.mark.parametrize("kw", [dict(fx=0.0), dict(fy=0.0), dict(fx=0.0, fy=0.0)])
def test_sin_sismo_en_una_direccion_se_abstiene(kw):
    with pytest.raises(ValueError, match="Abstención"):
        edificio_3d_fhe_contrato(_edificio(**kw))


def _muros(*my):
    return SolicitudRPiso(largo_x_m=18.0, largo_y_m=6.0, espesor_losa_m=0.10, fc_mpa=28.0, factor_rigidez_losa=0.5, n_pisos=3,
                          altura_entrepiso_m=3.0, irregularidades_planta=[], muros=[
                              *(MuroIn(direccion="y", posicion_m=p, longitud_m=l, espesor_m=0.2) for p, l in my),
                              *(MuroIn(direccion="x", posicion_m=p, longitud_m=4.0, espesor_m=0.2) for p in (0.0, 6.0))])


def test_muros_mas_largos_que_la_planta_se_rechazan():
    _muros((0.0, 3.0), (0.0, 3.0), (18.0, 6.0))                      # dos muros que caben en la misma línea
    for my in (((0.0, 60.0), (18.0, 6.0)), ((0.0, 6.0), (0.0, 6.0), (18.0, 6.0))):
        with pytest.raises(ValueError, match="suman"):
            _muros(*my)
