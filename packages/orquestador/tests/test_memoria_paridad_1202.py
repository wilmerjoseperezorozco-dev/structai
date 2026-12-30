"""#1202 y #826: la memoria del edificio lleva los avisos de la respuesta y no convierte «deriva sin evaluar» en «no cumple»."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.contrato_edificio_3d import SolicitudDisenoEdificio3D, disenar_edificio_3d_contrato  # noqa: E402


def _sol(alturas, col, viga, **kw):
    n = len(alturas)
    return SolicitudDisenoEdificio3D(nombre="E", divipola="08001", grupo_uso="I", luces_x_m=[6.0], luces_y_m=[5.0], alturas_piso_m=alturas,
                               columnas_mm=[col] * n, vigas_mm=[viga] * n, carga_muerta_kpa=5.0, carga_viva_kpa=1.8, perfil_suelo="D",
                               capacidad="DMO", fc_mpa=21.0, **kw)


def test_los_avisos_de_la_respuesta_estan_en_la_memoria():
    r = disenar_edificio_3d_contrato(_sol([3.0], 550, [400, 650], aa=0.10, av=0.10))
    assert any("Viento no evaluado" in a for a in r.advertencias)
    assert r.valor.memoria.advertencias == r.advertencias


def test_deriva_sin_evaluar_se_conserva():
    r = disenar_edificio_3d_contrato(_sol([6.0] * 6, 250, [300, 500], aa=0.20, av=0.20))
    assert r.valor.deriva.cumple is None and r.valor.memoria.resultados_analisis["cumple_deriva"] is None
    assert r.valor.memoria.estado == "NO CUMPLE" and any("Estabilidad" in f for f in r.valor.fallas)
