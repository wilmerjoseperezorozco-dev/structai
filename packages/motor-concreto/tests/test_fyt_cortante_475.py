"""C.11.4.2 / C.21.1.5.5 (#475): fyt usado en cortante ≤ 420 MPa. Criterios preregistrados en el issue.

1. Con fyt ≤ 420: cero cambio.
2. Con fyt > 420: Vs = Av·420·d/s (no Av·fyt·d/s); la separación se cierra, nunca se abre.
3. El confinamiento (Ash, C.21.6.4.4) sigue usando el fyt dado.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import columna as col
from src.contrato_elementos import SolicitudVigaConcreto, viga_contrato
from src.diseno_viga import DemandaViga, disenar
from src.viga import AREA_MM2, FYT_MAX_CORTANTE_MPA, Cargas, Materiales, Seccion, verificar

from test_contrato_elementos import VIGA


def test_tope_es_420_c_11_4_2():
    assert FYT_MAX_CORTANTE_MPA == 420.0
    assert Materiales(fyt=550).fyt_cortante == 420.0
    assert Materiales(fyt=280).fyt_cortante == 280.0


def test_vs_de_verificar_usa_420_c_11_4_2():
    sec = Seccion(b=300, h=500, barras_n=3, barras_dia="6", estribo_dia="3", estribo_s=150, recubrimiento=40)
    cargas = Cargas(15, 8, 5.0)
    vn = {f: next(v for v in verificar(sec, Materiales(fc=28, fy=420, fyt=f), cargas).verificaciones
                  if v.nombre.startswith("Cortante")).capacidad for f in (420, 550)}
    assert vn[550] == pytest.approx(vn[420])


DEM = DemandaViga(6.0, 220, 70, 150, 260, 120, 40, 160)


@pytest.mark.parametrize("nivel", ["DMI", "DMO", "DES"])
def test_disenar_viga_con_550_igual_a_420_c_21_1_5_5(nivel):
    """Con el tope, fyt = 550 da exactamente los mismos estribos que fyt = 420 (antes daba separaciones mayores)."""
    a = disenar(300, 600, DEM, nivel, Materiales(fc=28, fy=420, fyt=420))
    b = disenar(300, 600, DEM, nivel, Materiales(fc=28, fy=420, fyt=550))
    assert a and [(d.dia, d.estribo_dia, d.s_conf, d.s_centro) for d in a] == [(d.dia, d.estribo_dia, d.s_conf, d.s_centro) for d in b]


def test_confinamiento_ash_sigue_usando_fyt_dado_c_21_6_4_4():
    sec = col.SeccionColumna(500, 500, 3, "7", "4", 40.0)
    a420 = col.ash_requerido(sec, 100, Materiales(fc=28, fy=420, fyt=420), "DES")
    a550 = col.ash_requerido(sec, 100, Materiales(fc=28, fy=420, fyt=550), "DES")
    assert a550 == pytest.approx(a420 * 420 / 550)


def test_nota_visible_cuando_fyt_supera_420():
    base = {**VIGA, "materiales": {**VIGA["materiales"], "fyt_mpa": 420.0}}
    alto = {**VIGA, "materiales": {**VIGA["materiales"], "fyt_mpa": 520.0}}
    assert not any("C.11.4.2" in x for x in viga_contrato(SolicitudVigaConcreto(**base)).supuestos)
    assert any("C.11.4.2" in x and "520" in x for x in viga_contrato(SolicitudVigaConcreto(**alto)).supuestos)
