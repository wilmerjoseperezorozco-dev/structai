"""Pruebas del verificador dimensional (issue #577), con valores calculados a mano.

Conversiones usadas (g = 9,80665 m/s²):
  1 kgf/cm² = 9,80665 N / 1e-4 m² = 98 066,5 Pa  →  210 kgf/cm² = 20,59 MPa (−1,9 % de 21 MPa, dentro del 3 %)
  1 tf·m = 9 806,65 N·m                          →  18 tf·m = 176,5 kN·m (−1,9 % de 180 kN·m)
  1 psi = 6 894,757 Pa                           →  3 000 psi = 20,68 MPa (−1,5 % de 21 MPa)
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "packages" / "construdata"))

from verificador_dimensional import (  # noqa: E402
    AREA, CAUDAL, ESFUERZO, FUERZA, MOMENTO, PESO_UNITARIO, extraer, verificar,
)

CTX = "Según C.21.6.3.1 la cuantía está entre 0,01 y 0,04; f'c mínimo 21 MPa. Vu = 250 kN y Mu = 180 kN·m."


def _tipos(respuesta: str, contexto: str = CTX) -> list[str]:
    return [h.tipo for h in verificar(respuesta, contexto).hallazgos]


# ── extracción y conversión ──────────────────────────────────────────────────
@pytest.mark.parametrize("texto, unidad, dim, si", [
    ("21 MPa", "MPa", ESFUERZO, 21e6),
    ("210 kgf/cm²", "kgf/cm2", ESFUERZO, 210 * 98066.5),
    ("180 kN·m", "kN·m", MOMENTO, 180e3),
    ("180 kN-m", "kN·m", MOMENTO, 180e3),
    ("18 tf·m", "tf·m", MOMENTO, 18 * 9806.65),
    ("250 kN", "kN", FUERZA, 250e3),
    ("1.520 mm²", "mm2", AREA, 1520e-6),
    ("35 L/s", "L/s", CAUDAL, 0.035),
    ("18 kN/m³", "kN/m3", PESO_UNITARIO, 18e3),
    ("1.250,5 kN/m2", "kN/m2", ESFUERZO, 1250.5e3),
])
def test_extrae_y_convierte_a_si(texto, unidad, dim, si):
    (c,) = extraer(texto)
    assert c.unidad == unidad and c.dimension == dim
    assert c.valor_si == pytest.approx(si, rel=1e-9)


def test_los_numerales_de_la_norma_no_se_leen_como_cantidades():
    assert extraer("Ver C.21.6.3.1 y la Tabla A.4.2-1") == []


# ── coherencia símbolo–unidad ────────────────────────────────────────────────
@pytest.mark.parametrize("respuesta", ["Vu = 358 kN·m", "Mu = 180 kN", "f'c = 21 kN", "As = 1520 mm"])
def test_simbolo_con_dimension_equivocada(respuesta):
    assert _tipos(respuesta, "") == ["dimension_incoherente"]


@pytest.mark.parametrize("respuesta", ["Vu = 358 kN", "Mu = 180 kN·m", "f'c = 21 MPa", "As = 1520 mm²"])
def test_simbolo_con_dimension_correcta(respuesta):
    assert _tipos(respuesta, "") == []


# ── respaldo con conversión ──────────────────────────────────────────────────
@pytest.mark.parametrize("respuesta", [
    "Equivale a 210 kgf/cm².",   # 20,59 MPa
    "Equivale a 3000 psi.",      # 20,68 MPa
    "Mu = 18 tf·m",              # 176,5 kN·m
    "Vu = 250 kN",
])
def test_mismo_valor_fisico_en_otra_unidad_esta_respaldado(respuesta):
    assert _tipos(respuesta) == []


def test_mismo_numero_con_otra_dimension_es_cambio_de_unidad():
    # el detector anterior (#31) dejaba pasar este caso porque solo buscaba el número suelto
    assert _tipos("La resistencia es 21 kN.") == ["cambio_de_unidad"]


def test_mismo_numero_con_otro_prefijo_es_cambio_de_unidad():
    assert _tipos("f'c = 21 kPa") == ["cambio_de_unidad"]


def test_numero_ausente_es_solo_informativo():
    inf = verificar("El momento es 6,3 kN·m.", CTX)
    assert [h.tipo for h in inf.hallazgos] == ["sin_respaldo"]
    assert inf.graves == []


def test_la_masa_no_se_compara_con_fuerza():
    assert _tipos("Usar 268 kg de acero") == []


def test_informe_serializable():
    d = verificar("Vu = 358 kN·m", CTX).como_dict()
    assert d["n_graves"] == 1 and d["hallazgos"][0]["tipo"] == "dimension_incoherente"
