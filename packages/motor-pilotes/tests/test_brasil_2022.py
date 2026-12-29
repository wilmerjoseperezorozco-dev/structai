"""Contraste con pilotes de Brasil (#118): funciones puras y cifras publicadas. Sin los datos, que no se versionan."""
import json
import os
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, str(RAIZ / "validacion"))
import brasil_2022 as b  # noqa: E402

FILA = {"suelo_fuste": "Areia", "suelo_punta": "Areia", "n_fuste": 10.0, "n_punta": 20.0, "L": 12.0, "D": 0.30, "medido_kn": 900.0}


def test_clases_de_suelo():
    assert [b.suelo_motor(x) for x in ("Areia Argilosa", "Silte Arenoso", "Silte Argilo Arenoso", "Argila", "Silte")] == \
        ["arena", "limo_no_plastico", "cohesivo", "cohesivo", "cohesivo"]


def test_punta_de_meyerhof_a_mano():
    """Con N60 = N y sin agua: qp = 400·CN·N (límite) y el fuste es positivo."""
    import math
    s = b.Supuestos(energia=1.0, nf_frac=None)
    n1 = min(2.0, 0.77 * math.log10(1.92 / (18 * 12 / 1000))) * 20
    punta = 400 * n1 * math.pi * 0.3 ** 2 / 4
    q = b.calculado_kn(FILA, s)
    assert punta < q < punta + 1.9 * 2 * 20 * math.pi * 0.3 * 12


def test_poca_penetracion_baja_la_punta():
    assert b.calculado_kn(FILA, b.Supuestos(db_m=1.0)) < b.calculado_kn(FILA, b.Supuestos())


def test_el_veredicto_no_sobrevive_si_cambia_en_una_esquina():
    c = "CONSERVADOR: IC95 de λ por encima de 1"
    assert b.veredicto_robusto(c, [c, c]) == c
    assert b.veredicto_robusto(c, [c, "NO CONCLUYENTE: x"]).startswith("NO CONCLUYENTE")
    assert len(b.esquinas()) == 16


def test_cifras_publicadas():
    r = json.loads((RAIZ / "validacion" / "brasil_2022_resultados.json").read_text(encoding="utf-8"))
    assert r["principal_granular"]["n"] == 22 and r["principal_granular"]["lambda"] == pytest.approx(1.718)
    assert r["veredicto"].startswith("NO CONCLUYENTE") and "veredicto" not in r["por_suelo"]["fuste arena / punta arena"]
