"""Un solo peso unitario del concreto reforzado en todo el código (#463)."""
import importlib
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.cargador import cargar_motor
from src.constantes import GAMMA_CONCRETO_KN_M3

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def test_valor_b_3_2():
    assert GAMMA_CONCRETO_KN_M3 == pytest.approx(23.52)


def test_igual_a_motor_concreto():
    cargar_motor("motor-concreto", "motor_concreto")
    viga = importlib.import_module("motor_concreto.viga")
    assert viga.GAMMA_CONCRETO_REFORZADO_KN_M3 == GAMMA_CONCRETO_KN_M3


def test_igual_a_motor_cargas():
    cargar_motor("motor-cargas", "motor_cargas")
    avaluo = importlib.import_module("motor_cargas.avaluo")
    assert avaluo.GAMMA_CONCRETO_KN_M3 == pytest.approx(GAMMA_CONCRETO_KN_M3, abs=1e-12)


def test_no_queda_24_como_peso_del_concreto():
    patron = re.compile(r"(GAMMA_CONC\w*|PESO_\w*CONCRETO\w*|PESO_UNIT\w*)\s*(,\s*\w+\s*)?=\s*24(\.0)?\b")
    hallados = []
    for paquete in ("motor-concreto", "orquestador"):
        carpeta = os.path.join(RAIZ, paquete, "src")
        for nombre in os.listdir(carpeta):
            if nombre.endswith(".py"):
                with open(os.path.join(carpeta, nombre), encoding="utf-8") as f:
                    hallados += [f"{paquete}/{nombre}:{i}" for i, l in enumerate(f, 1) if patron.search(l)]
    assert not hallados, hallados
