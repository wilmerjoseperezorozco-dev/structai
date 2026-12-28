"""Guardas del registro de hipótesis: exclusiones justificadas (#1373) y veredictos con su efecto (#1374)."""
import copy
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import registro_hipotesis as rh

INFORME = "docs/RESULTADOS_X.md"
MOTIVO = "Informe descriptivo, sin hipótesis que contrastar"


@pytest.fixture()
def registro(monkeypatch):
    reg = copy.deepcopy(rh.cargar())
    versionados = rh.archivos_versionados()
    monkeypatch.setattr(rh, "archivos_versionados", lambda: versionados + [INFORME])
    return reg


def _errores(reg):
    return [e for e in rh.validar(reg) if "fuentes_sin_hipotesis" in e or "efecto" in e]


def test_informe_sin_declarar_falla_y_con_motivo_pasa(registro):
    assert any(INFORME in e for e in _errores(registro))
    registro["fuentes_sin_hipotesis"] = {INFORME: MOTIVO}
    assert _errores(registro) == []
    assert f"| {INFORME} | {MOTIVO} |" in rh.markdown(registro)


@pytest.mark.parametrize("motivo", ["", "   ", "x", None])
def test_exclusion_sin_motivo_falla(registro, motivo):
    registro["fuentes_sin_hipotesis"] = {INFORME: motivo}
    assert any("motivo" in e for e in _errores(registro))


@pytest.mark.parametrize("ruta,texto", [("docs/RESULTADOS_NO_EXISTE.md", "no existe"), ("README.md", "no es un informe")])
def test_exclusion_de_una_ruta_que_no_corresponde_falla(registro, ruta, texto):
    registro["fuentes_sin_hipotesis"] = {INFORME: MOTIVO, ruta: MOTIVO}
    assert any(texto in e for e in _errores(registro))


def test_exclusion_de_un_informe_ya_registrado_falla(registro):
    fuente = next(f for h in registro["hipotesis"] for f in h["fuentes"] if rh.PATRON_INFORME.search(f))
    registro["fuentes_sin_hipotesis"] = {INFORME: MOTIVO, fuente: MOTIVO}
    assert any("ya es fuente" in e for e in _errores(registro))


def test_veredicto_que_concluye_exige_efecto(registro):
    registro["fuentes_sin_hipotesis"] = {INFORME: MOTIVO}
    next(h for h in registro["hipotesis"] if h["veredicto"] == "CONFIRMADA")["efecto"] = " "
    assert any("sin 'efecto'" in e for e in _errores(registro))
