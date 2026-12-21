"""#1264: la respuesta declara si la búsqueda por pisos alcanzó a correr."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import contrato_por_pisos as cpp  # noqa: E402
from src.contrato_por_pisos import SolicitudPorPisos  # noqa: E402

BASE = dict(luces_m=[5.0], alturas_piso_m=[3.0, 3.0], carga_muerta_kn_m=20.0, carga_viva_kn_m=8.0, calidad_concreto="4000",
            perfil_suelo="D", municipio="Barranquilla", departamento="Atlántico", columnas_mm=[400.0, 500.0], bases_mm=[300.0], alturas_viga_mm=[450.0, 550.0])


def test_sin_tiempo_declara_que_es_el_uniforme(monkeypatch):
    monkeypatch.setattr(cpp, "LIMITE_BUSQUEDA_S", 0.0)
    r = cpp.disenar_por_pisos_contrato(SolicitudPorPisos(**BASE))
    o = r.valor.optimalidad
    assert o.busqueda_por_pisos_ejecutada is False and o.tiempo_agotado and o.tiempo_biblioteca_s >= 0
    if r.valor.asignacion is not None:
        assert r.valor.asignacion.costo_cop == r.valor.uniforme.costo_cop
        assert any("MISMA sección" in a for a in r.advertencias)


def test_con_tiempo_la_busqueda_corre():
    r = cpp.disenar_por_pisos_contrato(SolicitudPorPisos(**BASE))
    assert r.valor.optimalidad.busqueda_por_pisos_ejecutada is True


def test_presupuesto_agotado_es_determinista_y_se_declara(monkeypatch):
    """#1268: el corte por trabajo no depende del reloj; dos llamadas iguales dan la misma respuesta."""
    monkeypatch.setattr(cpp, "PRESUPUESTO_BUSQUEDA", 4 * cpp.pp.PESO_EVALUACION)   # alcanza solo para la biblioteca
    a = cpp.disenar_por_pisos_contrato(SolicitudPorPisos(**BASE))
    b = cpp.disenar_por_pisos_contrato(SolicitudPorPisos(**BASE))
    for r in (a, b):
        o = r.valor.optimalidad
        assert o.presupuesto_agotado and not o.tiempo_agotado and not o.busqueda_completa
        assert o.trabajo_usado <= o.presupuesto_trabajo
        assert any("presupuesto de trabajo" in x for x in r.advertencias)
    assert a.valor.asignacion == b.valor.asignacion


def test_trabajo_usado_se_reporta_y_cabe_en_el_presupuesto():
    o = cpp.disenar_por_pisos_contrato(SolicitudPorPisos(**BASE)).valor.optimalidad
    assert 0 < o.trabajo_usado <= o.presupuesto_trabajo == cpp.PRESUPUESTO_BUSQUEDA
    assert o.presupuesto_agotado is False
