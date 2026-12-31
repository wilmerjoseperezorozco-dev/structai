"""Lote 18 (#221: cambio de vigencia con el almacén caído y efectos de otra versión)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dag_proyecto import Almacen, Nodo, Orquestador  # noqa: E402
from dag_proyecto.flujo import Flujo, Paso  # noqa: E402


class _Falla(Almacen):
    fallar = False

    def marcar_obsoleto(self, id_):
        if self.fallar:
            raise OSError("almacén caído")
        super().marcar_obsoleto(id_)


def test_si_falla_la_limpieza_la_vigente_es_la_nueva_entera_y_se_reintenta():
    al = _Falla()
    o = Orquestador([Nodo("a", "1", (), ("x",), lambda p, e: {"v": p["x"]}), Nodo("b", "1", ("a",), (), lambda p, e: {"v": e["a"].resultado["v"] + 1})],
                    "n", al)
    r1 = o.ejecutar({"x": 1})
    al.fallar = True
    with pytest.raises(OSError):
        o.ejecutar({"x": 2})
    al.fallar = False
    r2 = o.ejecutar({"x": 2})
    assert o._vigente == {k: v.id for k, v in r2.items()} and not o._por_marcar
    assert {al.obtener(a.id).estado for a in r1.values()} == {"obsoleto"} and {al.obtener(a.id).estado for a in r2.values()} == {"vigente"}
    r3 = o.ejecutar({"x": 1})                                  # se puede volver
    assert {al.obtener(a.id).estado for a in r3.values()} == {"vigente"}


def test_un_efecto_servido_de_otra_version_se_declara_y_no_se_repite():
    hechos = []

    def flujo(version, registro=None):
        return Flujo("p", "1", [Paso("e", version, (), ("x",), lambda p, e: hechos.append(version) or {"v": version}, efecto=True)], "n",
                     registro_efectos=registro)

    f1 = flujo("1")
    f1.ejecutar({"x": 1}, idempotency_key="k")
    r = flujo("2", f1.registro_efectos).ejecutar({"x": 1}, idempotency_key="k")
    assert hechos == ["1"] and r.de_otra_version == ["e"] and r.artefactos["e"].version_motor == "1"
    assert f1.ejecutar({"x": 1}, idempotency_key="k").de_otra_version == []
