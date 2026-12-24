"""#1515: el catálogo del chat contra el contrato real del API, y cada motor llamado solo desde el expediente."""
from __future__ import annotations

import pytest
import solicitudes_validas as sv
from test_robustez_entradas import CASOS, cliente  # noqa: F401  (fixture; importa main.py, que agrega los paquetes a la ruta)

from contrato_motor.expediente import Dato, Expediente, catalogo_chat, ejecutar, preparar  # noqa: E402

BASES = sv.cargar()
ESQUEMAS = {p: (e, comp) for p, e, comp in CASOS}
CATALOGO = catalogo_chat()


def _expediente(h, cuerpo) -> Expediente:
    por_campo = {c.campo: c for c in h.campos}
    return Expediente(datos=tuple(Dato(magnitud=por_campo[k].magnitud, valor=v, unidad=por_campo[k].unidad, origen="usuario",
                                       prueba="solicitud de prueba", confirmado=True) for k, v in cuerpo.items()))


@pytest.mark.parametrize("h", CATALOGO.values(), ids=CATALOGO)
def test_el_catalogo_declara_exactamente_los_campos_del_contrato(h):
    esquema, comp = ESQUEMAS[h.ruta]
    assert {c.campo for c in h.campos} == set(sv.resolver(esquema, comp)["properties"])


@pytest.mark.parametrize("h", CATALOGO.values(), ids=CATALOGO)
def test_desde_el_expediente_da_lo_mismo_que_la_llamada_directa(h, cliente):  # noqa: F811
    esquema, comp = ESQUEMAS[h.ruta]
    for cuerpo in BASES[h.ruta]:
        exp = _expediente(h, cuerpo)
        p = preparar(h, exp, esquema, comp)
        p = preparar(h, exp, esquema, comp, acepta_asumidos=frozenset(a.campo for a in p.asumidos))
        assert (p.estado, p.argumentos) == ("LISTA", cuerpo)
        r = ejecutar(p, h, lambda ruta, args: cliente.post(ruta, json=args)).resultado
        assert r.status_code == 200 and r.json() == cliente.post(h.ruta, json=cuerpo).json()


@pytest.mark.parametrize("h", CATALOGO.values(), ids=CATALOGO)
def test_sin_un_obligatorio_o_sin_confirmarlo_no_se_llama_al_motor(h):
    esquema, comp = ESQUEMAS[h.ruta]
    todos = frozenset(sv.resolver(esquema, comp)["properties"])

    def prohibido(*_):
        raise AssertionError("se llamó al motor")

    for cuerpo in BASES[h.ruta]:
        exp = _expediente(h, cuerpo)
        obligatorias = {c.magnitud for c in h.campos if c.campo in sv.resolver(esquema, comp).get("required", [])}
        assert obligatorias
        for d in exp.datos:
            if d.magnitud in obligatorias:
                sin = Expediente(datos=tuple(x for x in exp.datos if x is not d))
                p = preparar(h, sin, esquema, comp, acepta_asumidos=todos)
                assert p.estado == "FALTAN_DATOS" and d.magnitud in {f.magnitud for f in p.faltantes}
                assert ejecutar(p, h, prohibido).resultado is None
            propuesto = Expediente(datos=tuple(x if x is not d else d.model_copy(update={"confirmado": False}) for x in exp.datos))
            p = preparar(h, propuesto, esquema, comp, acepta_asumidos=todos)
            assert p.estado == "POR_CONFIRMAR" and ejecutar(p, h, prohibido).resultado is None
