"""#528: avisos de obra. Referencia: los límites que dio Wilmer (2026-12-27) y la separación libre calculada a mano."""
import importlib
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import constructibilidad as ob  # noqa: E402
from src import contrato_por_pisos as cpp  # noqa: E402
from src import remediacion as rem  # noqa: E402

COL = importlib.import_module("motor_concreto.columna")


def _sol(n=5, **kw):
    return cpp.SolicitudPorPisos(**{**dict(luces_m=[6.0, 6.0], alturas_piso_m=[3.0] * n, columnas_mm=[400.0, 500.0], bases_mm=[300.0],
                                           alturas_viga_mm=[500.0, 600.0], carga_muerta_kn_m=22.0, carga_viva_kn_m=8.0, calidad_concreto="4000",
                                           perfil_suelo="C", departamento="Atlántico", municipio="Barranquilla"), **kw})


@pytest.mark.parametrize("n, libre", [(4, 104.3), (5, 72.7), (6, 53.7)])
def test_la_congestion_empieza_donde_la_ve_la_obra(n, libre):
    """Columna 50×50, recubrimiento 40, estribo #3 (9,5) y barras #7 (22,2): 12, 16 y 20 barras."""
    d = COL.DisenoColumna(500.0, 500.0, n, "7", "3", "DES", 100.0, 150.0, 500.0, 20, ())
    a_mano = (500 - 2 * (40 + 9.525 + 22.225 / 2)) / (n - 1) - 22.225
    assert d.separacion_libre(40.0) == pytest.approx(a_mano, abs=0.1) and a_mano == pytest.approx(libre, abs=0.6)
    assert (ob.congestion([(1, a_mano, d.n_barras)]) is not None) == (n == 6)


def test_ochenta_por_ochenta_en_cinco_pisos_avisa_y_manda_a_muros():
    t = ob.tamano_poco_usual(5, 800.0, 850.0, 6.0)
    assert "800 mm" in t and "850 mm" in t and "muros" in t and "no de la NSR-10" in t
    assert ob.tamano_poco_usual(5, 550.0, 600.0, 6.0) is None
    assert ob.tamano_poco_usual(5, 550.0, 700.0, 9.0) is None         # con luces de más de 8 m la viga alta es normal
    assert ob.tamano_poco_usual(6, 800.0, 850.0, 6.0) is None         # el criterio se dio hasta 5 pisos


def test_cambios_de_seccion():
    assert ob.cambios_de_seccion([500.0] * 5) is None
    assert "1 vez en 5 pisos" in ob.cambios_de_seccion([500.0, 500.0, 500.0, 400.0, 400.0])
    assert ob.cambios_de_seccion([600.0] * 3 + [500.0] * 4) is None
    assert ob.cambios_de_seccion([600.0] * 6 + [500.0]) is not None
    assert [ob.columnas_distintas_por_obra(n) for n in (1, 5, 6, 8, 9, 10)] == [1, 1, 2, 2, 3, 3]


def test_por_defecto_una_sola_columna_hasta_cinco_pisos_y_se_puede_cambiar():
    r = cpp.disenar_por_pisos_contrato(_sol())
    assert r.valor.asignacion.factible and len({x.columna_mm for x in r.valor.asignacion.pisos}) == 1
    assert any("max_columnas_distintas lo cambia" in x for x in r.supuestos)
    libre = cpp.disenar_por_pisos_contrato(_sol(max_columnas_distintas=5))
    assert libre.valor.asignacion.costo_cop <= r.valor.asignacion.costo_cop * (1 + 1e-9)
    assert not any("max_columnas_distintas lo cambia" in x for x in libre.supuestos)


def test_el_aviso_no_cambia_el_resultado_y_llega_a_la_respuesta():
    r = cpp.disenar_por_pisos_contrato(_sol(columnas_mm=[700.0], alturas_viga_mm=[700.0]))
    assert r.valor.asignacion.factible and any("muros estructurales" in a for a in r.advertencias)


def test_la_seccion_sugerida_al_abstenerse_tambien_avisa():
    s = _sol(perfil_suelo="D", departamento="Risaralda", municipio="Pereira", alturas_viga_mm=[500.0], empalmes_mecanicos=True)
    r = next(x for x in rem.remediar_diseno(cpp.proyecto_por_pisos(s), s.columnas_mm, s.bases_mm, s.alturas_viga_mm) if x.seccion_mm)
    assert max(r.seccion_mm[0] - 550.0, r.seccion_mm[2] - 600.0) > 0 and "muros estructurales" in r.mensaje
