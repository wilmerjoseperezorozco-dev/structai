"""Lote 10 de la auditoría (#236, #435, #819): artículos del texto consolidado, tabla 36, caudal de incendio y SUDS."""
import json
import os
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.caudales import calcular_caudales  # noqa: E402
from src.ptar import _lodos_activados  # noqa: E402
from src.schemas import CaudalesRequest  # noqa: E402
from src.verificador_res0330 import verificar_res0330  # noqa: E402

RAIZ = Path(__file__).resolve().parents[3]
TEMAS = {166: "CAUDAL DE DISEÑO", 191: "UASB", 193: "LODOS ACTIVADOS", 194: "FILTROS PERCOLADORES", 198: "ANAEROBIAS",
         199: "FACULTATIVAS", 200: "MADURACIÓN", 201: "BORDE LIBRE", 202: "SISTEMAS LAGUNARES", 218: "MANTENIMIENTO DE LAGUNAS"}


def test_cada_articulo_citado_trata_de_lo_que_se_cita():
    texto = (RAIZ / "scripts/ingesta/res0330/res0330_consolidada.json").read_text(encoding="utf-8")
    for n, tema in TEMAS.items():
        assert re.search(rf"ARTÍCULO {n}\. [^.]*{tema}", texto), (n, tema)
    ptar = (RAIZ / "packages/motor-aquai/src/ptar.py").read_text(encoding="utf-8")
    lagunas = (RAIZ / "packages/motor-aquai/src/lagunas.py").read_text(encoding="utf-8")
    citados = {int(x) for x in re.findall(r"RES0330\}, art\. (\d+)", ptar + lagunas)}
    assert citados <= {134, 166, 183, 191, 193, 194, 198, 199, 200, 201}


def test_aireacion_extendida_dice_que_no_cumple_la_tabla_36():
    avisos, borde = [], []
    r = _lodos_activados(1000, 500, avisos, borde)
    # Px = 0,5·480/(1 + 1)/0,8 = 150 kg/d; V = 150·20/3,5 = 857,14 m³; F/M = 500/(857,14·2,8) = 0,2083; Lv = 0,5833
    assert r["volumen_reactor_m3"] == 857.14 and r["f_m_d"] == 0.2083 and r["carga_volumetrica_kg_m3_d"] == 0.5833
    # mínimo por F/M: 500/(0,10·2,8) = 1 785,71; por Lv: 500/0,3 = 1 666,67; por 20 h: 833,33
    assert r["cumple_tabla36"] is False and r["volumen_minimo_tabla36_m3"] == 1785.71
    assert "tabla 36" in avisos[0] and "pasaría de 30 h" in avisos[0] and borde          # 1785,71/1000·24 = 42,9 h
    avisos = []
    _lodos_activados(1000, 250, avisos, [])                                              # 892,86 m³ → 21,4 h: sí es posible
    assert "893 m³" in avisos[0] and "30 h: el agua" not in avisos[0]


def _caudales(pob, **kw):
    return calcular_caudales(CaudalesRequest(poblacion_diseno=pob, altura_msnm=10, **kw))


def test_zona_de_incendio_omitida_queda_advertida():
    r = _caudales(30000)
    assert r.Qci_ls == 10 and any("30 L/s" in a and "zona_incendio" in a for a in r.advertencias)
    assert not any("zona_incendio" in a for a in _caudales(30000, zona_incendio="unifamiliar").advertencias)
    assert not any("zona_incendio" in a for a in _caudales(5000).advertencias)            # un hidrante, sin importar el uso


@pytest.mark.parametrize("viable,red,estado", [
    (None, 35, "requiere_criterio"), (None, 0, "requiere_criterio"), (True, None, "requiere_criterio"), (True, 0, "no_cumple"),
    (True, 30, "cumple"), (True, 35, "cumple"), (False, None, "requiere_criterio"), (False, 35, "requiere_criterio")])
def test_suds_no_se_aprueba_sin_viabilidad_y_reduccion(viable, red, estado):
    v = verificar_res0330(reduccion_pico_suds_pct=red, suds_viable=viable)["verificaciones_normativas"]
    assert [x.estado for x in v] == [estado]


def test_sin_datos_de_suds_no_se_verifica():
    assert verificar_res0330()["verificaciones_normativas"] == []


def test_la_pagina_no_presenta_el_ras_2000_como_vigente():
    datos = json.loads((RAIZ / "apps/web/src/data/comparativas.json").read_text(encoding="utf-8"))
    assert "RAS 2000" not in json.dumps(datos, ensure_ascii=False)


@pytest.mark.parametrize("razon,d_D", [(0.999999, 0.8196), (1.0, 0.8196)])
def test_manning_en_seccion_llena_exacta_no_salta_a_tubo_lleno(razon, d_D):
    from src.manning import _hidraulica_seccion_llena, _relaciones_seccion_parcial
    qf, vf = _hidraulica_seccion_llena(0.3, 0.005, 0.010)
    y, v = _relaciones_seccion_parcial(razon * qf, qf, vf, 0.3)
    assert y == pytest.approx(d_D, abs=2e-4)
    th = 2 * __import__("math").acos(1 - 2 * y)
    area = 0.3**2 / 8 * (th - __import__("math").sin(th))
    assert v * area == pytest.approx(razon * qf, rel=1e-6)                 # Q = V·A
    assert _relaciones_seccion_parcial(1.02 * qf, qf, vf, 0.3)[0] == 1.0   # por encima de Qf sigue el criterio conservador
