"""#118/#559 tramos sin describir bajo la zapata equivalente; #823 filas y columnas enteras."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "contrato-motor"))

import pytest

from src.axial import Estrato, Pilote
from src.contrato_api import SolicitudAsentamientoPilotes, asentamiento_pilotes_contrato
from src.grupo import capacidad_grupo


def _r(*topes, **kw):
    capas = [dict(z_tope_m=z, espesor_m=2.0, sigma0_kpa=150.0, sigma_p_kpa=300.0, cc=0.30, cr=0.05, e0=0.90) for z in topes]
    base = dict(carga_permanente_kn=1000.0, seccion="cuadrada", ancho_m=0.4, longitud_m=15.0, ep_mpa=25000.0, filas=3, columnas=3,
                separacion_m=1.2, db_m=10.0, caso_zapata_equivalente="b_friccion_arcilla", suelo_bajo_zapata="cohesivo",
                estratos_compresibles=capas, tipo_cimentacion="aislada")
    return asentamiento_pilotes_contrato(SolicitudAsentamientoPilotes(**{**base, **kw}))


@pytest.mark.parametrize("topes", [(3.0,), (0.0, 5.0)])
def test_hueco_deja_el_cumplimiento_sin_evaluar(topes):
    r = _r(*topes)
    assert r.valor["cumple"] is None and any("Sin describir" in a for a in r.advertencias)


def test_perfil_continuo_o_declarado_cumple():
    assert _r(0.0, 2.0).valor["cumple"] is True
    assert _r(3.0, huecos_no_compresibles="Arena densa, sondeo 4").valor["cumple"] is True


def test_exceder_el_limite_no_se_oculta():
    assert _r(3.0, carga_permanente_kn=200000.0).valor["cumple"] is False


@pytest.mark.parametrize("filas,columnas", [(0, 2), (-2, -2), (1.5, 2), (True, 2)])
def test_grupo_rechaza_filas_o_columnas_no_enteras(filas, columnas):
    e = [Estrato(espesor_m=30.0, gamma_kn_m3=18.0, gamma_sat_kn_m3=19.0, comportamiento="no_drenado", su_kpa=50.0)]
    p = Pilote(seccion="circular", ancho_m=0.5, longitud_m=15.0, tipo="excavado")
    with pytest.raises(ValueError, match="enteros"):
        capacidad_grupo(e, p, filas=filas, columnas=columnas, separacion_m=1.5, nivel_freatico_m=None, combinacion="cm_cv_normal",
                        eficiencia="ninguna")
