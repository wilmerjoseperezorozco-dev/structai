"""#891: cambiar los metadatos de un resultado guardado, sin tocar el número, debe detectarse al reutilizarlo."""
import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dag_proyecto import Almacen, AlmacenJSON, Nodo, Orquestador  # noqa: E402
from dag_proyecto.flujo import Flujo, Paso, RegistroEfectos  # noqa: E402

CAMBIOS = [dict(nodo="otro"), dict(version_motor="9"), dict(norma_version="otra norma"), dict(hash_entrada="0" * 64), dict(entradas=("zz",))]
NODOS = [Nodo("a", "1", (), ("x",), lambda p, e: {"y": p["x"]}), Nodo("b", "1", ("a",), (), lambda p, e: {"z": e["a"].resultado["y"]})]


@pytest.mark.parametrize("cambio", CAMBIOS, ids=lambda c: next(iter(c)))
def test_metadatos_alterados_no_se_reutilizan(cambio):
    al = Almacen()
    b = Orquestador(NODOS, "N", al).ejecutar({"x": 1})["b"]
    al.guardar(replace(b, **cambio))
    with pytest.raises(ValueError, match="metadatos almacenados"):
        Orquestador(NODOS, "N", al).ejecutar({"x": 1})


@pytest.mark.parametrize("cambio", CAMBIOS, ids=lambda c: next(iter(c)))
def test_lo_mismo_en_el_flujo_atomico(cambio):
    al = Almacen()
    f = Flujo("f", "1", [Paso("a", "1", (), ("x",), lambda p, e: p["x"]), Paso("b", "1", ("a",), (), lambda p, e: 2)], "N", almacen=al)
    al.guardar(replace(f.ejecutar({"x": 1}).artefactos["b"], **cambio))
    with pytest.raises(ValueError, match="metadatos almacenados"):
        f.ejecutar({"x": 1})


def test_archivo_json_con_la_norma_cambiada(tmp_path):
    al = AlmacenJSON(tmp_path)
    b = Orquestador(NODOS, "N", al).ejecutar({"x": 1})["b"]
    ruta = tmp_path / f"{b.id}.json"
    ruta.write_text(json.dumps({**json.loads(ruta.read_text(encoding="utf-8")), "norma_version": "NSR-98"}), encoding="utf-8")
    with pytest.raises(ValueError, match="norma_version"):
        Orquestador(NODOS, "N", al).ejecutar({"x": 1})


def test_efecto_registrado_de_otro_paso_se_rechaza():
    reg, veces = RegistroEfectos(), []
    f = Flujo("f", "1", [Paso("e", "1", (), (), lambda p, a: veces.append(1) or 1, efecto=True)], "N", registro_efectos=reg)
    f.ejecutar({}, idempotency_key="k")
    (llave, a), = reg._datos.items()
    reg._datos[llave] = replace(a, nodo="otro")
    with pytest.raises(ValueError, match="nodo"):
        f.ejecutar({}, idempotency_key="k")
    assert veces == [1]                                    # no repite la escritura


def test_cambiar_solo_el_estado_sigue_permitido():
    al = Almacen()
    a = Orquestador(NODOS, "N", al).ejecutar({"x": 1})["a"]
    al.marcar_obsoleto(a.id)
    assert Orquestador(NODOS, "N", al).ejecutar({"x": 1})["a"].estado == "vigente"
