"""Cotas físicas de entrada (#1508): lo imposible se rechaza con el nombre del campo; lo raro pero real, no."""
import copy
import json
from pathlib import Path

import pytest

from test_robustez_entradas import cliente  # noqa: F401  (fixture)

BASES = json.loads((Path(__file__).parent / "datos" / "solicitudes_validas.json").read_text(encoding="utf-8"))


def _con(ruta, campo, valor):
    """La primera solicitud válida que trae el campo, con el valor puesto en todas sus apariciones."""
    for base in BASES[ruta]:
        c, n = copy.deepcopy(base), 0

        def poner(x):
            nonlocal n
            for k, v in (x.items() if isinstance(x, dict) else enumerate(x) if isinstance(x, list) else ()):
                if k == campo:
                    x[k], n = ([valor] * len(v) if isinstance(v, list) else valor), n + 1
                else:
                    poner(v)
        poner(c)
        if n:
            return c
    raise AssertionError(f"ninguna base de {ruta} trae {campo}")


# Casi todos son el mismo descuido: la unidad equivocada.
IMPOSIBLES = [
    ("/concreto/zapata", "fc_mpa", 210.0),                      # kg/cm² en MPa
    ("/concreto/zapata", "fy_mpa", 4200.0),
    ("/orquestador/portico-integral", "fy_mpa", 4200.0),
    ("/orquestador/portico-integral", "b_mm", 250_000.0),
    ("/geopot/laboratorio/concreto", "fc_diseno_MPa", 210.0),
    ("/geopot/laboratorio/mezcla", "asentamiento_mm", 310.0),   # el cono mide 300 mm
    ("/geopot/laboratorio/suelos/cbr", "densidad_seca", 1900.0),  # kg/m³ en g/cm³
    ("/geotecnia/portante", "gamma_sat_kn_m3", 2000.0),         # kg/m³ en kN/m³
    ("/geotecnia/portante", "c_kpa", 10_000.0),                 # Pa en kPa
    ("/geotecnia/asentamiento", "e0", 90.0),                    # porcentaje en relación
    ("/pilotes/capacidad", "separacion_m", 1200.0),             # mm en m
    ("/resistencia/torsion", "g_mpa", 80_000_000.0),            # kPa en MPa
    ("/vias/ntc/121", "densidad_g_cm3", 3100.0),
    ("/vias/ntc/3502", "ph", 14.5),
    ("/aquai/hidraulica/ariete", "diametro_interno_mm", 200_000.0),
]

# Valores extremos que sí existen en la obra o el laboratorio.
RAROS = [
    ("/geotecnia/asentamiento", "e0", 15.0),                    # turba
    ("/geotecnia/asentamiento", "cc", 9.0),
    ("/geopot/laboratorio/suelos/cbr", "humedad_pct", 900.0),
    ("/geopot/laboratorio/suelos/uscs", "ll", 600.0),           # bentonita
    ("/geopot/laboratorio/mezcla", "asentamiento_mm", 230.0),
    ("/resistencia/axial", "e_mpa", 1_000_000.0),               # diamante
    ("/vias/ntc/3459", "cloruros_mg_l", 19_000.0),              # agua de mar
    ("/vias/ntc/121", "tiempo_fraguado_inicial_min", 0.0),      # fuera de norma: se informa, no se rechaza
]


@pytest.mark.parametrize("ruta,campo,valor", IMPOSIBLES)
def test_lo_imposible_se_rechaza_nombrando_el_campo(cliente, ruta, campo, valor):  # noqa: F811
    r = cliente.post(ruta, json=_con(ruta, campo, valor))
    assert r.status_code == 422, r.text[:300]
    assert any(campo in e["loc"] and e["type"].startswith("less_than") for e in r.json()["detail"]), r.text[:300]


@pytest.mark.parametrize("ruta,campo,valor", RAROS)
def test_lo_raro_pero_real_no_se_rechaza_por_cota(cliente, ruta, campo, valor):  # noqa: F811
    r = cliente.post(ruta, json=_con(ruta, campo, valor))
    assert r.status_code < 500
    detalle = r.json().get("detail") if r.status_code == 422 else None
    assert not (isinstance(detalle, list) and any(campo in e["loc"] for e in detalle)), r.text[:300]
