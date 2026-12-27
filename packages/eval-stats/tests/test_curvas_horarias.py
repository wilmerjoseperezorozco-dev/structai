"""EN25c con series sintéticas de respuesta conocida: un río que sube y baja en horas."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts", "hidro"))
from curvas_horarias import clasificar  # noqa: E402


def rio(desde, hasta, coef, caudal_h_desde=None, paso=1, ruido=0.0):
    """Nivel horario con crecidas de horas, Q = c·(h − 1)^1,6 con c por año, y el caudal medio diario que publicaría la estación."""
    t = np.arange(np.datetime64(f"{desde}-01-01T00", "h"), np.datetime64(f"{hasta + 1}-01-01T00", "h"))
    i = np.arange(len(t))
    h = np.rint(300 + 60 * np.sin(2 * np.pi * i / 8766) + 90 * np.sin(2 * np.pi * i / 31) ** 8)
    a = t.astype("datetime64[Y]").astype(int) + 1970
    q = np.array([coef(x) for x in range(desde, hasta + 1)])[a - desde] * (h / 100 - 1) ** 1.6 * (1 + ruido * np.sin(i * 1.7))
    ts, d = t.astype("datetime64[s]"), t.astype("datetime64[D]")
    dias, ini = np.unique(d, return_index=True)
    diario = dias.astype("datetime64[s]"), np.add.reduceat(q, ini) / 24
    con = a >= (caudal_h_desde or desde)
    return (ts[::paso], h[::paso]), (ts[con], q[con]), diario


def test_curva_vieja_con_caudal_horario_completo():
    r = clasificar(*rio(2010, 2024, lambda a: 50))
    assert (r["clase"], r["edad"], r["via_diaria"]) == ("ANTIGUA", 14, False)


def test_encuentra_el_cambio():
    r = clasificar(*rio(2010, 2024, lambda a: 45 if a < 2019 else 50))
    assert (r["clase"], r["edad"]) == ("NUEVA", 5)


def test_usa_el_caudal_diario_donde_no_hay_horario():
    r = clasificar(*rio(2008, 2024, lambda a: 50, caudal_h_desde=2020))
    assert (r["clase"], r["edad"], r["via_diaria"]) == ("ANTIGUA", 16, True)
    r = clasificar(*rio(2008, 2024, lambda a: 46 if a < 2017 else 50, caudal_h_desde=2020))
    assert (r["clase"], r["edad"], r["via_diaria"]) == ("NUEVA", 7, True)


def test_serie_corta_no_se_cuenta_como_nueva():
    assert clasificar(*rio(2019, 2024, lambda a: 50))["clase"] == "SIN_ANOS"


def test_se_abstiene_sin_curva_unica_o_sin_datos_recientes():
    assert clasificar(*rio(2012, 2024, lambda a: 50, ruido=0.2))["clase"] == "NO_EVALUABLE"
    assert clasificar(*rio(2005, 2020, lambda a: 50))["motivo"] == "sin pares horarios desde 2023"


def test_a_ciegas_llega_a_la_misma_respuesta_y_solo_usa_el_ultimo_ano_de_horas():
    from validar_horario import a_ciegas
    for coef, clase in ((lambda a: 50, "ANTIGUA"), (lambda a: 45 if a < 2019 else 50, "NUEVA")):
        real, ciega = a_ciegas(*rio(2010, 2024, coef))
        assert real["clase"] == ciega["clase"] == clase
        assert not real["via_diaria"] and ciega["via_diaria"]


def test_puntuar_exige_muestra_y_castiga_las_falsas_antiguas():
    from validar_horario import puntuar
    A, N = "ANTIGUA", "NUEVA"
    assert puntuar([(A, A)] * 20 + [(N, N)] * 20)["veredicto"] == "CONFIRMADA"
    assert puntuar([(A, A)] * 20 + [(N, N)] * 18 + [(N, A)] * 2)["veredicto"] == "NO_CONFIRMADA"
    assert puntuar([(A, A)] * 35 + [(N, N)] * 5)["veredicto"] == "NO_EVALUABLE"
    assert puntuar([("SIN_ANOS", A)] * 50)["respuesta_conocida"] == 0
