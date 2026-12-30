import json

import ezdxf
import pytest

from src.muro_contencion import GeometriaMuro, Relleno, SueloApoyo, _poligono
from src.muro_exportar import cantidades_json, contorno, exportar_dxf, exportar_json, memoria
from src.muro_optimizador import CasoMuro, optimizar

C = CasoMuro(3.0, Relleno(18.0, 30.0, 5.0, 10.0), SueloApoyo(30.0, 200.0), a_max_g=0.15)


def test_el_contorno_tiene_el_area_de_concreto_del_verificador():
    for tip in ("estandar", "dentellon", "bandeja"):
        s = optimizar(C, tip)
        area = _poligono(contorno(s.geometria))[0]
        assert area == pytest.approx(s.diseno.concreto_m3_m, rel=2e-3), tip


def test_json_y_dxf_se_generan_y_se_leen(tmp_path):
    s = optimizar(C, "dentellon")
    j = exportar_json(C, s.geometria, s.diseno, tmp_path / "m.json")
    datos = json.loads(j.read_text(encoding="utf-8"))
    assert datos["cantidades"]["partidas"][0]["unidad"] == "m3" and datos["memoria"]["cumple"] is True
    assert any(v["estado"] == "HIPÓTESIS" for v in datos["memoria"]["verificaciones"]) and datos["memoria"]["no_verificado"]
    dxf = exportar_dxf(s.geometria, tmp_path / "m.dxf")
    pol = list(ezdxf.readfile(dxf).modelspace().query("LWPOLYLINE"))
    assert len(pol) == 1 and pol[0].closed


def test_memoria_incluye_sismo_solo_si_hay_a_max():
    s = optimizar(C, "estandar")
    assert any("seudoestático" in v["item"] for v in memoria(C, s.geometria, s.diseno)["verificaciones"])


@pytest.mark.parametrize("perfil", ["lineal", "parabolico"])
@pytest.mark.parametrize("dentellon", [{}, {"dentellon_prof": 0.5, "dentellon_ancho": 0.4}])
@pytest.mark.parametrize("y, esp", [(1.03, 0.02), (1.0, 0.25), (0.05, 0.02), (3.9, 0.05)])
def test_la_bandeja_sale_completa_aunque_caiga_entre_puntos_1667(perfil, y, esp, dentellon):
    from dataclasses import replace
    g = GeometriaMuro(h_pantalla=4.0, h_zapata=0.4, t_corona=0.25, t_base=0.45, b_puntera=0.6, b_talon=1.6, perfil=perfil, **dentellon)
    sin = _poligono(contorno(g))[0]
    con = _poligono(contorno(replace(g, bandeja_y=y, bandeja_vuelo=0.8, bandeja_esp=esp)))[0]
    x = lambda v: float(g.espesor_pantalla(v))                    # la cara inclinada mueve el borde de la bandeja: área de paralelogramo
    assert con - sin == pytest.approx(0.8 * esp + (x(y) - x(y + esp)) * esp / 2, abs=2e-3 * esp + 1e-4)


def test_el_dxf_declara_milimetros_y_mide_lo_mismo_al_reabrirlo_1667(tmp_path):
    g = GeometriaMuro(h_pantalla=4.0, h_zapata=0.4, t_corona=0.25, t_base=0.45, b_puntera=0.6, b_talon=1.6, bandeja_y=1.03, bandeja_vuelo=0.8, bandeja_esp=0.02)
    doc = ezdxf.readfile(exportar_dxf(g, tmp_path / "b.dxf"))
    assert (doc.header["$INSUNITS"], doc.header["$MEASUREMENT"]) == (4, 1)
    pts = [(x / 1000, y / 1000) for x, y, *_ in doc.modelspace().query("LWPOLYLINE")[0].get_points()]
    assert _poligono(pts)[0] == pytest.approx(_poligono(contorno(g))[0], rel=1e-6) and max(y for _, y in pts) == pytest.approx(4.4)
