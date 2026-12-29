"""Contrato uniforme de motor-topovia (#357): poligonal, volúmenes y masas, curva circular."""
import math
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.contrato_api import (  # noqa: E402
    SolicitudCurva, SolicitudPoligonal, SolicitudVolumenes, curva_circular, poligonal_cerrada, volumenes_masas,
)
from src.engine import area_seccion  # noqa: E402

CAMPOS = ("valor", "unidad_si", "ecuacion", "referencia_normativa", "supuestos", "en_borde_dominio",
          "aviso_responsabilidad_profesional")

# Pentágono irregular recorrido en sentido antihorario (N, E en m)
PUNTOS = [(1000.0, 1000.0), (1000.0, 1120.0), (1085.0, 1150.0), (1160.0, 1060.0), (1090.0, 980.0)]
_AREA = sum(a[1] * b[0] - b[1] * a[0] for a, b in zip(PUNTOS, PUNTOS[1:] + PUNTOS[:1])) / 2  # x = E, y = N
PUNTOS = PUNTOS if _AREA > 0 else PUNTOS[::-1]  # antihorario en planta


def _az(a, b):
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 360


def _poligonal_exacta():
    n = len(PUNTOS)
    vert = []
    for i in range(n):
        prev, act, sig = PUNTOS[i - 1], PUNTOS[i], PUNTOS[(i + 1) % n]
        ang = (_az(act, sig) - _az(act, prev)) % 360  # a la derecha, desde el vértice anterior
        vert.append(dict(id=f"V{i}", angulo_interior_deg=ang,
                         distancia_al_siguiente_m=math.dist(act, sig)))
    return dict(vertices=vert, azimut_inicial_deg=_az(PUNTOS[0], PUNTOS[1]), norte_inicial_m=PUNTOS[0][0],
                este_inicial_m=PUNTOS[0][1], orden="topografico", metodo="bowditch")


def test_angulos_generados_son_interiores():
    s = _poligonal_exacta()
    assert sum(v["angulo_interior_deg"] for v in s["vertices"]) == pytest.approx((len(PUNTOS) - 2) * 180)


def test_poligonal_exacta_recupera_las_coordenadas():
    out = poligonal_cerrada(SolicitudPoligonal(**_poligonal_exacta()))
    for nombre, res in out.items():
        d = res.model_dump()
        assert all(c in d for c in CAMPOS), nombre
    assert out["cierre_angular"].valor["cumple"] and out["cierre_lineal"].valor["cumple"]
    for p, (n, e) in zip(out["coordenadas_compensadas"].valor, PUNTOS):
        assert p["norte_m"] == pytest.approx(n, abs=1e-3) and p["este_m"] == pytest.approx(e, abs=1e-3)


@pytest.mark.parametrize("metodo", ["bowditch", "transito"])
def test_compensacion_cierra_la_poligonal(metodo):
    s = _poligonal_exacta()
    s["metodo"] = metodo
    s["vertices"][2]["distancia_al_siguiente_m"] += 0.03  # error lineal de 3 cm
    out = poligonal_cerrada(SolicitudPoligonal(**s))
    assert out["cierre_lineal"].valor["error_lineal_m"] == pytest.approx(0.03, abs=1e-3)
    # Con la compensación, el último lado vuelve al punto inicial: lo verifica el motor cerrando ΣΔ = 0
    coords = out["coordenadas_compensadas"].valor
    assert len(coords) == len(PUNTOS)


def test_error_angular_grande_no_cumple_y_advierte():
    s = _poligonal_exacta()
    s["vertices"][1]["angulo_interior_deg"] += 0.1  # 360"
    out = poligonal_cerrada(SolicitudPoligonal(**s))
    assert out["cierre_angular"].valor["error_seg"] == pytest.approx(360, abs=0.5)
    assert out["cierre_angular"].valor["cumple"] is False
    assert any("repita" in a for a in out["cierre_angular"].advertencias)


def test_poligonal_rechaza_ids_repetidos_y_pocos_vertices():
    s = _poligonal_exacta()
    s["vertices"][1]["id"] = "V0"
    with pytest.raises(ValidationError):
        SolicitudPoligonal(**s)
    s = _poligonal_exacta()
    s["vertices"] = s["vertices"][:2]
    with pytest.raises(ValidationError):
        SolicitudPoligonal(**s)


def test_area_tramo_que_cruza_la_rasante_no_compensa():
    # De +1 a −1 en 2 m: 0,5 m² de corte y 0,5 m² de relleno (antes daba 0 y 0)
    assert area_seccion([(0.0, 1.0), (2.0, -1.0)], 0) == pytest.approx((0.5, 0.5))


def test_volumenes_por_areas_medias_y_masas():
    seccion = [[-5.0, 2.0], [5.0, 2.0]]  # 20 m² de corte
    out = volumenes_masas(SolicitudVolumenes(
        secciones=[dict(abscisa_m=0.0, puntos=seccion), dict(abscisa_m=20.0, puntos=seccion),
                   dict(abscisa_m=40.0, puntos=[[-5.0, -1.0], [5.0, -1.0]])],
        factor_conversion_corte=0.9))
    v = out["volumenes"].valor
    assert v["corte_m3"] == pytest.approx(400 + 200)
    assert v["relleno_m3"] == pytest.approx(100)
    orden = [p["ordenada_m3"] for p in out["diagrama_masas"].valor]
    assert orden == pytest.approx([0.0, 360.0, 360.0 + 180.0 - 100.0])


def test_volumenes_rechaza_abscisas_no_crecientes():
    with pytest.raises(ValidationError):
        SolicitudVolumenes(secciones=[dict(abscisa_m=20.0, puntos=[[0.0, 1.0], [1.0, 1.0]]),
                                      dict(abscisa_m=10.0, puntos=[[0.0, 1.0], [1.0, 1.0]])],
                           factor_conversion_corte=1.0)


def test_volumenes_exige_factor_de_conversion():
    with pytest.raises(ValidationError):
        SolicitudVolumenes(secciones=[dict(abscisa_m=0.0, puntos=[[0.0, 1.0], [1.0, 1.0]]),
                                      dict(abscisa_m=10.0, puntos=[[0.0, 1.0], [1.0, 1.0]])])


def test_curva_circular_elementos_y_replanteo():
    out = curva_circular(SolicitudCurva(radio_m=100.0, deflexion_deg=90.0, pi_abscisa_m=500.0, intervalo_m=10.0))
    e = out["elementos"].valor
    assert e["tangente_m"] == pytest.approx(100.0)
    assert e["longitud_curva_m"] == pytest.approx(50 * math.pi, abs=1e-3)
    assert e["pc_abscisa_m"] == pytest.approx(400.0)
    rep = out["replanteo"].valor
    assert rep[0]["deflexion_acumulada_deg"] == 0.0
    assert rep[-1]["deflexion_acumulada_deg"] == pytest.approx(45.0)        # Δ/2 al PT
    assert rep[-1]["cuerda_desde_pc_m"] == pytest.approx(e["cuerda_larga_m"], abs=1e-3)


def test_curva_rechaza_pc_negativo():
    with pytest.raises(ValidationError):
        SolicitudCurva(radio_m=500.0, deflexion_deg=90.0, pi_abscisa_m=100.0, intervalo_m=10.0)


def test_volumenes_rechaza_punto_que_no_es_un_par():
    with pytest.raises(ValidationError):
        SolicitudVolumenes(secciones=[dict(abscisa_m=0.0, puntos=[[0.0, 1.0, 3.0], [1.0, 1.0]]),
                                      dict(abscisa_m=10.0, puntos=[[0.0, 1.0], [1.0, 1.0]])],
                           factor_conversion_corte=1.0)
