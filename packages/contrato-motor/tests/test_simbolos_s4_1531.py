"""S4 de #1531: el experimento guardado se puede repetir y su conclusión sale de sus datos."""
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from contrato_motor.simbolos import diccionario

CARPETA = Path(__file__).resolve().parents[3] / "scripts" / "evaluacion" / "simbolos_1531"
_spec = importlib.util.spec_from_file_location("medir_busqueda_1531", CARPETA / "medir_busqueda.py")
medir_busqueda = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(medir_busqueda)
R = json.loads((CARPETA / "resultado.json").read_text(encoding="utf-8"))


def test_las_preguntas_son_las_que_se_congelaron_antes_de_medir():
    texto = (CARPETA / "preguntas.json").read_text(encoding="utf-8")
    assert hashlib.sha256(texto.encode()).hexdigest() == "b43cd56a6b80f59a464fc632dd2d4f140ce681b2e48ca9fc067b2f9d24a9c003"
    ps, mags = json.loads(texto)["preguntas"], diccionario()
    assert len(ps) == 50 and all(p["correctos"] and p["plantilla"].split("{")[1].split("}")[0] in mags for p in ps)


def test_la_conclusion_sale_de_los_puestos_guardados():
    p = R["puestos"]
    assert medir_busqueda.comparar(p["palabras"], p["tecla"]) == R["tecla_contra_palabras"]
    assert R["tecla_contra_palabras"]["no_inferior"] and not R["simbolo_contra_palabras"]["no_inferior"]


def test_comparar_reconoce_una_forma_peor_y_no_mezcla_preguntas():
    base = [[i, 1] for i in range(50)]
    peor = [[i, 0 if i < 10 else 1] for i in range(50)]
    r = medir_busqueda.comparar(base, peor)
    assert r["pierde"] == 10 and not r["no_inferior"]
    assert medir_busqueda.comparar(base, base)["no_inferior"]
    assert medir_busqueda.comparar([[1, 9]], [[1, 8]], muestras=100)["gana"] == 1       # el puesto 9 queda fuera de los 8
    with pytest.raises(ValueError):
        medir_busqueda.comparar(base, peor[:-1])
