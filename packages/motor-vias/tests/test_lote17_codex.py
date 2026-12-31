"""Lote 17 (#106, #110): el catálogo flexible no manda en la losa y las actividades salen siempre en el mismo orden."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import MantenimientoRequest, PavimentosRequest, diagnosticar_mantenimiento, disenar_pavimento  # noqa: E402

RIG = dict(tipo_pavimento="concreto", tipo_via="primaria", tpd=1000, cbr_subrasante=8, modulo_reaccion_k=50, modulo_rotura_concreto=4.5)


@pytest.mark.parametrize("w18", [0.05, 60])
def test_la_losa_no_hereda_los_limites_de_la_tabla_sn(w18):
    r = disenar_pavimento(PavimentosRequest(**RIG, esals_millones=w18))
    texto = " ".join(r["sugerencias"] + r["resultados"]["estructura"]["advertencias"])
    assert "fuera del catálogo" not in texto.lower() and ("tabla SN" in texto) is (w18 == 60)


def test_actividades_sin_repetir_y_la_reparacion_primero():
    a = diagnosticar_mantenimiento(MantenimientoRequest(tipo_via="primaria", tipo_mantenimiento="rutinario", deterioro_tipo="bache",
                                                    deterioro_gravedad="alta", area_afectada=2, profundidad=8))
    v = a["actividades"] if isinstance(a, dict) else a.actividades
    assert len(v) == len(set(v)) and v[0].startswith(("Demarc", "Corte", "Delimit", "Bache", "Excav"))
