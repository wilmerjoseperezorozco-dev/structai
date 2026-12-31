"""Lote 17 (#1240, #274): límites laterales del cortante con carga móvil y exención de un piso en la vía espectral."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.contrato_clasicos import SolicitudInfluencia, influencia_contrato  # noqa: E402
from tests.test_modal3d import _solicitud  # noqa: E402
from src.contrato_3d import edificio_3d_espectral_contrato  # noqa: E402


def _cortante(x, ejes, puntos=4):
    s = SolicitudInfluencia(nodos=[(0, 0), (10, 0)], elementos=[dict(i=0, j=1, E=2e8, A=0.01, I=1e-4)],
                            apoyos={0: (True, True, False), 1: (False, True, False)}, respuestas=[dict(tipo="cortante", x_m=x)],
                            puntos_por_elemento=puntos, carga_movil=[dict(carga_kn=p, distancia_m=d) for p, d in ejes])
    return influencia_contrato(s).valor.lineas[0].carga_movil


@pytest.mark.parametrize("x", [2.5, 4.0, 7.3])
@pytest.mark.parametrize("puntos", [4, 9])
def test_un_eje_a_cada_lado_de_la_seccion(x, puntos):
    m = _cortante(x, [(100, 0)], puntos)                       # viga simple: +P(L − x)/L y −P·x/L
    assert {round(abs(m.maximo), 5), round(abs(m.minimo), 5)} == {round(10 * (10 - x), 5), round(10 * x, 5)}


def _un_piso(**kw):
    s = _solicitud(**kw).model_dump()
    e = s["edificio"]
    e["nodos"] = e["nodos"][: len(e["nodos"]) // 2]
    n = len(e["nodos"])
    e["elementos"] = [x for x in e["elementos"] if x["i"] < n and x["j"] < n]
    e["pisos"] = e["pisos"][:1]
    e["apoyos"] = {k: v for k, v in e["apoyos"].items() if int(k) < n}
    return s


def _espectral(acomodan, **kw):
    s = _un_piso(**kw)
    s["edificio"]["particiones_acomodan_deriva"] = acomodan
    return edificio_3d_espectral_contrato(type(_solicitud())(**s))["espectral"]


def test_la_exencion_de_un_piso_vale_tambien_en_la_via_espectral():
    si, no = _espectral(True).valor, _espectral(False).valor
    assert si["sin_limite_un_piso"] is True and no["sin_limite_un_piso"] is False
    assert si["uso_max_limite"] == pytest.approx(no["uso_max_limite"])
    assert si["cumple_deriva"] is True and no["cumple_deriva"] is (no["uso_max_limite"] <= 1.0)


def test_i_unitario_avisa_que_no_sirve_para_disenar_elementos():
    sitio = dict(aa=0.25, av=0.25, perfil="D", grupo_uso="IV", sistema_periodo="porticos_concreto")
    a, b = (_espectral(False, sitio=sitio, deriva_con_I_unitario=u) for u in (True, False))
    assert a.valor["coef_importancia_usado"] == 1.0 and b.valor["coef_importancia_usado"] == 1.5
    assert any("SOLO para la deriva" in x for x in a.advertencias) and not any("SOLO para la deriva" in x for x in b.advertencias)
