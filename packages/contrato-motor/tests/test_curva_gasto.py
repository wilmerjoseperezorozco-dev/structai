"""EN25/EN11: edad de la curva nivel–caudal con series sintéticas de respuesta conocida."""
import math
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from contrato_motor.curva_gasto import edad_curva, edad_curva_por_sesgo, revisar_caudal  # noqa: E402


def serie(desde: int, hasta: int, coef, ruido=lambda i: 1.0):
    """Nivel que oscila entre 2 y 6 m y Q = c·(h − 1)^1,6, con c por año."""
    h, q, d, i = {}, {}, date(desde, 1, 1), 0
    while d <= date(hasta, 12, 31):
        h[d] = round(400 + 200 * math.sin(2 * math.pi * i / 365.25))
        q[d] = coef(d.year) * (h[d] / 100 - 1) ** 1.6 * ruido(i)
        d, i = d + timedelta(days=1), i + 1
    return h, q


def test_encuentra_el_ano_del_cambio():
    e = edad_curva(*serie(2010, 2024, lambda a: 80 if a < 2018 else 100))
    assert (e.estado, e.sin_cambio_desde, e.ultimo_ano_distinto, e.edad_anos) == ("EVALUADA", 2018, 2017, 6)


def test_un_cambio_menor_que_la_tolerancia_no_se_detecta():
    assert edad_curva(*serie(2010, 2024, lambda a: 99 if a < 2018 else 100)).edad_anos == 14


def test_sin_curva_unica_no_evalua():
    e = edad_curva(*serie(2020, 2024, lambda a: 100, lambda i: 1 + 0.2 * math.sin(i * 1.7)))
    assert e.estado == "NO_EVALUABLE" and e.edad_anos is None


def test_datos_vacios_o_escasos():
    assert edad_curva({}, {}).motivo == "sin nivel y caudal a la vez"
    h, q = serie(2024, 2024, lambda a: 100)
    corto = list(h)[:40]
    assert edad_curva({d: h[d] for d in corto}, q).motivo == "pocos días recientes"


def test_no_extrapola_fuera_del_rango_reciente():
    h, q = serie(2015, 2024, lambda a: 100)
    h = {d: v + (1000 if d.year < 2020 else 0) for d, v in h.items()}  # niveles antiguos nunca vistos en el último año
    assert edad_curva(h, q).sin_cambio_desde == 2020


def test_la_rotura_posterior_a_la_curva_obliga_a_abstenerse():
    vieja = edad_curva(*serie(2010, 2024, lambda a: 100))
    nueva = edad_curva(*serie(2010, 2024, lambda a: 80 if a < 2022 else 100))
    regla = revisar_caudal(vieja, date(2021, 8, 27))
    assert regla is not None and regla.hipotesis == "DVT-EN11-1488" and regla.accion == "ABSTENERSE"
    assert revisar_caudal(nueva, date(2021, 8, 27)) is None


def _crecidas(i):
    """Caudal medio diario disperso alrededor de la curva, como en un río que sube y baja en horas."""
    return 1 + 0.09 * math.sin(i * 1.7) + 0.03 * math.sin(i * 0.61)


def test_el_metodo_por_sesgo_encuentra_el_cambio_donde_el_diario_no_puede():
    s = serie(2010, 2024, lambda a: 85 if a < 2018 else 100, _crecidas)
    assert edad_curva(*s).estado == "NO_EVALUABLE"
    e = edad_curva_por_sesgo(*s)
    assert (e.estado, e.sin_cambio_desde, e.ultimo_ano_distinto) == ("EVALUADA", 2018, 2017)


def test_el_metodo_por_sesgo_no_inventa_cambios():
    assert edad_curva_por_sesgo(*serie(2010, 2024, lambda a: 100, _crecidas)).edad_anos == 14
    limpia = serie(2010, 2024, lambda a: 80 if a < 2018 else 100)
    assert edad_curva_por_sesgo(*limpia) == edad_curva(*limpia)


def test_el_metodo_por_sesgo_se_abstiene_con_demasiada_dispersion():
    s = serie(2020, 2024, lambda a: 100, lambda i: 1 + 0.6 * math.sin(i * 1.7))
    assert edad_curva_por_sesgo(*s).estado == "NO_EVALUABLE"
    assert edad_curva_por_sesgo({}, {}).motivo == "sin nivel y caudal a la vez"
