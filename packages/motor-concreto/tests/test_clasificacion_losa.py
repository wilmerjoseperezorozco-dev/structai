"""Una o dos direcciones (C.13.1.6). El reparto se contrasta con la placa elástica de Navier, ajena al motor."""
import itertools
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src.clasificacion_losa import SolicitudClasificacionLosa, clasificar_losa


def _f(lx, ly, bordes="vvvv", sistema="maciza", nervios=None, ancho=0):
    m = {"v": "viga", "m": "muro", "l": "libre", "c": "solo_columnas"}
    i, d, a, b = (m[x] for x in bordes)
    return clasificar_losa(SolicitudClasificacionLosa(luz_x_m=lx, luz_y_m=ly, ancho_apoyos_mm=ancho, sistema=sistema, nervios_paralelos_a=nervios,
                                                      borde_izquierdo=i, borde_derecho=d, borde_inferior=a, borde_superior=b,
                                                      carga_mayorada_kn_m2=10))


@pytest.mark.parametrize("lx,ly,bordes,sistema,nervios,esperado,direccion", [
    (4, 5, "vvvv", "maciza", None, "dos_direcciones", None),
    (4, 8, "vvvv", "maciza", None, "dos_direcciones", None),              # relación 2 exacta: la norma dice «mayor que 2»
    (4, 8.1, "vvvv", "maciza", None, "una_direccion", "x"),
    (9, 4, "mmmm", "maciza", None, "una_direccion", "y"),
    (5, 5, "llvv", "maciza", None, "una_direccion", "y"),                 # cuadrada, pero con dos bordes libres
    (8, 3, "vvll", "maciza", None, "una_direccion", "x"),                 # carga por la luz LARGA
    (5, 5, "vvvv", "nervada_una_direccion", "x", "una_direccion", "x"),
    (5, 5, "vvvv", "colaborante", "y", "una_direccion", "y"),
    (5, 5, "vvvv", "reticular", None, "dos_direcciones", None),
    (2, 5, "vlll", "maciza", None, "voladizo", "x"),
    (5, 5, "vlvl", "maciza", None, "no_clasificable", None),
    (5, 5, "vvvl", "maciza", None, "no_clasificable", None),
    (5, 5, "llll", "maciza", None, "no_clasificable", None),
    (6, 6, "cccc", "maciza", None, "dos_direcciones", None),
    (4, 9, "cccc", "maciza", None, "no_clasificable", None),
    (5, 5, "vvcc", "maciza", None, "no_clasificable", None),
    (5, 5, "llvv", "nervada_una_direccion", "x", "no_clasificable", None)])   # nervios sin apoyo
def test_escenarios(lx, ly, bordes, sistema, nervios, esperado, direccion):
    v = _f(lx, ly, bordes, sistema, nervios).valor
    assert (v.trabaja_en, v.direccion_principal) == (esperado, direccion), v.conclusion


def test_girar_la_losa_no_cambia_el_resultado():
    otro = {"x": "y", "y": "x", None: None}
    for bordes in map("".join, itertools.product("vlc", repeat=4)):
        for lx, ly in ((4, 5), (4, 9), (6, 6)):
            for sis, ner in (("maciza", None), ("nervada_una_direccion", "x"), ("reticular", None)):
                a, b = _f(lx, ly, bordes, sis, ner).valor, _f(ly, lx, bordes[2:] + bordes[:2], sis, otro[ner]).valor
                assert a.trabaja_en == b.trabaja_en and a.calculo_siguiente == b.calculo_siguiente
                assert otro[a.direccion_principal] == b.direccion_principal or lx == ly and ner is None
                assert sorted(round(x.area_m2, 9) for x in a.areas) == sorted(round(x.area_m2, 9) for x in b.areas)


def test_las_areas_suman_el_panel():
    for bordes in map("".join, itertools.product("vlc", repeat=4)):
        for lx, ly in ((4, 5), (4, 9), (7, 3)):
            v = _f(lx, ly, bordes).valor
            if v.areas:
                n = 4 if v.areas[0].forma == "cuarto_de_panel" else 1
                assert n * sum(a.area_m2 for a in v.areas if a.forma != "minimo_45_grados") == pytest.approx(lx * ly)
            assert sum(r.cumple for r in v.reglas) >= (v.trabaja_en == "una_direccion")


def test_trapecio_y_triangulo_a_mano():
    v = _f(4, 6).valor
    d = {a.apoyo: a for a in v.areas}
    assert d["borde inferior"].area_m2 == 4 and d["borde izquierdo"].area_m2 == 8      # 4·4/4 y 4·(12 − 4)/4
    assert d["borde izquierdo"].carga_media_kn_m == pytest.approx(80 / 6)


def test_las_vigas_cortas_no_quedan_en_cero():
    v = _f(3, 9).valor
    corto = [a for a in v.areas if a.forma == "minimo_45_grados"]
    assert len(corto) == 2 and corto[0].area_m2 == pytest.approx(9 / 4)


def _navier(r):
    """(Mcorto, Mlargo) en el centro de una placa apoyada en cuatro bordes, ν = 0, en q·a²; a = 1, b = r."""
    ma = mb = 0.0
    for i in range(1, 80, 2):
        for j in range(1, 80, 2):
            c = 16 / math.pi ** 4 * math.sin(i * math.pi / 2) * math.sin(j * math.pi / 2) / (i * j * (i ** 2 + (j / r) ** 2) ** 2)
            ma, mb = ma + c * i ** 2, mb + c * (j / r) ** 2
    return ma, mb


def test_por_que_dos_es_el_limite():
    """Con relación 2 la franja corta ya toma más del 75 % del momento de una dirección (q·a²/8) y la larga, menos del 20 %; con 1, iguales."""
    a, b = _navier(1.0)
    assert a == pytest.approx(b)
    a, b = _navier(2.0)
    assert a / 0.125 > 0.75 and b / 0.125 < 0.20
    assert _navier(4.0)[0] / 0.125 == pytest.approx(1, abs=0.03)
    assert _f(4, 8).valor.fraccion_por_luz_corta == pytest.approx(16 / 17)


def test_caso_limite_y_entradas_incoherentes():
    assert any("Caso límite" in a for a in _f(4, 7.9, ancho=300).advertencias)
    assert not any("Caso límite" in a for a in _f(4, 5).advertencias)
    assert any("LARGA" in a for a in _f(8, 3, "vvll").advertencias)
    for malo in (dict(sistema="nervada_una_direccion"), dict(nervios="x")):
        with pytest.raises(ValidationError):
            _f(4, 5, **malo)
