"""Lote 15 (#150): tipos del proyecto, escritura simultánea y huella de los datos de emisiones."""
import json
import sys
import threading
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dag_proyecto import AlmacenJSON, Artefacto, hash_canonico  # noqa: E402
from dag_proyecto import motores  # noqa: E402

SOL = dict(luces_m=[4.0], alturas_piso_m=[3.0], carga_muerta_kn_m=20.0, carga_viva_kn_m=8.0, calidad_concreto="3000", fy_mpa=420.0,
           recubrimiento_mm=40.0, perfil_suelo="D", grupo_uso="I", columnas_mm=[300.0], b_mm=[250.0], h_mm=[300.0], E_mpa=20000.0, q_adm_kpa=150.0,
           profundidad_desplante_m=1.2, peso_unitario_relleno_kn_m3=18.0, asentamiento_max_mm=25.0, ks_kn_m3=None, fc_mpa=21.0)


@pytest.mark.parametrize("cambio", [dict(E_mpa=True), dict(carga_viva_kn_m=True), dict(luces_m=[True]), dict(luces_m=[0.0]), dict(h_mm=[-300.0]),
                                    dict(ks_kn_m3=-1.0), dict(ks_kn_m3=0.0), dict(ks_kn_m3=float("nan")), dict(alturas_piso_m=[float("inf")])])
def test_entradas_imposibles_se_rechazan(cambio):
    motores.SolicitudProyectoEstructural(**SOL)
    with pytest.raises(ValidationError):
        motores.SolicitudProyectoEstructural(**{**SOL, **cambio})


def test_deposito_si_es_booleano():
    assert motores.SolicitudProyectoEstructural(**SOL, deposito_o_bodega=True).deposito_o_bodega is True


def test_dos_hilos_guardan_el_mismo_artefacto(tmp_path):
    dato = {"v": 1}
    a = Artefacto("x", "n", "1", "N", "h", hash_canonico(dato), (), dato)
    alm, barrera, errores = AlmacenJSON(tmp_path), threading.Barrier(8), []

    def escribir():
        try:
            barrera.wait()
            for _ in range(15):
                alm.guardar(a)
        except Exception as e:
            errores.append(e)
    hilos = [threading.Thread(target=escribir) for _ in range(8)]
    [h.start() for h in hilos]
    [h.join() for h in hilos]
    assert errores == [] and [p.name for p in tmp_path.iterdir()] == ["x.json"]
    assert json.loads((tmp_path / "x.json").read_text(encoding="utf-8"))["id"] == "x"


def test_los_factores_de_emision_entran_en_la_version():
    carpetas = [motores._PAQUETES / d for d in motores._DATOS["orquestador"]]
    assert all(list(c.glob("*.json")) for c in carpetas) and any(c.name == "factores_emision" for c in carpetas)
