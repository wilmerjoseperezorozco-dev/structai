"""#685: una zapata sin ningún arreglo de barras posible no puede «cumplir» con As = ∞ y cero barras."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import zapata as z
from src.viga import Materiales


def test_sin_arreglo_no_cumple(monkeypatch):
    suelo = z.Suelo(q_adm_kpa=200.0)
    cargas = z.CargasZapata(P_serv=300.0, P_u=420.0)
    m = Materiales(21.0, 420.0)
    bien = z.verificar(1.6, 1.6, 400.0, 300.0, 300.0, cargas, suelo, m)
    assert bien.cumple
    monkeypatch.setattr(z, "_barras", lambda *a, **k: None)
    mal = z.verificar(1.6, 1.6, 400.0, 300.0, 300.0, cargas, suelo, m)
    assert not mal.cumple
    assert [v.norma for v in mal.verificaciones if not v.cumple] == ["C.7.6.1", "C.7.6.1"]
