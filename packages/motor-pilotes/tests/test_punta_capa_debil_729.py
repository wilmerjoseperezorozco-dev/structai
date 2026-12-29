"""#729: la punta toma el estrato más débil dentro de 3·D bajo la punta; sin perfil o sin datos en esa zona no se certifica."""
import pytest

from src.arena_spt import EstratoSPT, capacidad_spt, qp_limite_spt
from src.axial import ZONA_PUNTA_DIAMETROS, Estrato, NC_PUNTA_ARCILLA, Pilote, capacidad_individual
from src.contrato_api import SolicitudPilotes, pilotes_contrato
from src.mixto import capacidad_mixta

D = 0.5
FUERTE, DEBIL = 150.0, 30.0


def _arcilla(esp, su):
    return Estrato(espesor_m=esp, gamma_kn_m3=18.0, comportamiento="no_drenado", su_kpa=su)


def _pil(L, tipo="excavado"):
    return Pilote(seccion="circular", ancho_m=D, longitud_m=L, tipo=tipo)


def _ind(L, perfil):
    return capacidad_individual(perfil, _pil(L), nivel_freatico_m=None, combinacion="cm_cv_normal")


PERFIL = [_arcilla(10.0, FUERTE), _arcilla(10.0, DEBIL)]       # contacto fuerte/débil a 10 m


@pytest.mark.parametrize("L, su_gob, reducida", [
    (8.0, FUERTE, False),      # 2 m sobre el contacto > 3·D = 1,5 m: la capa débil no entra
    (9.0, DEBIL, True),        # 1 m sobre el contacto: dentro de 3·D
    (10.0, DEBIL, True),       # justo en el contacto: antes mandaba el estrato fuerte (último tramo)
    (12.0, DEBIL, False),      # ya dentro del débil
])
def test_punta_antes_en_y_despues_de_la_interfaz(L, su_gob, reducida):
    r = _ind(L, PERFIL)
    assert r["qp_unitaria_kpa"] == pytest.approx(NC_PUNTA_ARCILLA * su_gob)
    assert r["punta_reducida_por_capa_debil"] is reducida
    assert r["zona_punta_cubierta"] is True


def test_invertido_debil_sobre_fuerte_no_sube_la_punta():
    r = _ind(10.0, [_arcilla(10.0, DEBIL), _arcilla(10.0, FUERTE)])
    assert r["qp_unitaria_kpa"] == pytest.approx(NC_PUNTA_ARCILLA * DEBIL)     # la regla solo reduce
    assert r["punta_reducida_por_capa_debil"] is False


@pytest.mark.parametrize("espesor_fuerte", [9.2, 9.6, 10.0])
def test_espesor_de_la_capa_fuerte(espesor_fuerte):
    r = _ind(9.0, [_arcilla(espesor_fuerte, FUERTE), _arcilla(10.0, DEBIL)])
    dentro = espesor_fuerte - 9.0 < ZONA_PUNTA_DIAMETROS * D
    assert r["punta_reducida_por_capa_debil"] is dentro


def test_perfil_que_termina_en_la_punta_no_cubre_la_zona():
    r = _ind(10.0, [_arcilla(10.0, FUERTE)])
    assert r["zona_punta_cubierta"] is False


def test_capa_drenada_sin_qp_bajo_la_punta_queda_sin_evaluar():
    perfil = [_arcilla(10.0, FUERTE),
              Estrato(espesor_m=10.0, gamma_kn_m3=18.0, comportamiento="drenado", c_kpa=0.0, phi_deg=30.0, k_lateral=1.0)]
    r = _ind(10.0, perfil)
    assert r["estratos_zona_punta_sin_evaluar"] == [1]
    assert r["qp_unitaria_kpa"] == pytest.approx(NC_PUNTA_ARCILLA * FUERTE)


def test_spt_arena_densa_sobre_suelta():
    perfil = [EstratoSPT(espesor_m=12.0, gamma_kn_m3=18.0, n60=40.0, suelo="arena"),
              EstratoSPT(espesor_m=10.0, gamma_kn_m3=18.0, n60=5.0, suelo="arena")]
    p = _pil(12.0, "hincado")
    r = capacidad_spt(perfil, p, nivel_freatico_m=None, combinacion="cm_cv_normal")
    assert r["estrato_punta_gobierna"] == 1
    assert r["qp_unitaria_kpa"] == pytest.approx(qp_limite_spt(perfil[1], p, r["sigma_v_ef_punta_kpa"]))
    assert r["qp_unitaria_kpa"] < r["qp_unitaria_estrato_apoyo_kpa"]


def test_mixto_arena_sobre_arcilla_blanda():
    perfil = [EstratoSPT(espesor_m=12.0, gamma_kn_m3=18.0, n60=35.0, suelo="arena"), _arcilla(10.0, 20.0)]
    r = capacidad_mixta(perfil, _pil(12.0), nivel_freatico_m=None, combinacion="cm_cv_normal")
    assert r["estrato_punta_gobierna"] == 1
    assert r["qp_unitaria_kpa"] == pytest.approx(NC_PUNTA_ARCILLA * 20.0)


def _sol(estratos, L=10.0, reaccion=100.0):
    return SolicitudPilotes(estratos=estratos, nivel_freatico_m=None, seccion="circular", ancho_m=D, longitud_m=L,
                            tipo="excavado", filas=1, columnas=1, separacion_m=None, combinacion="cm_cv_normal",
                            eficiencia_grupo="ninguna", reaccion_vertical_kn=reaccion)


def _e(esp, su):
    return {"espesor_m": esp, "gamma_kn_m3": 18.0, "comportamiento": "no_drenado", "su_kpa": su}


def test_contrato_no_certifica_si_el_perfil_no_cubre_la_zona():
    r = pilotes_contrato(_sol([_e(10.0, FUERTE)]))
    assert r.valor["estado_verificacion"] == "no_verificado" and r.valor["cumple"] is None
    assert r.en_borde_dominio and any("NO VERIFICADO" in a and "#729" in a for a in r.advertencias)


def test_contrato_con_capa_debil_modelada_puede_concluir_e_informa():
    r = pilotes_contrato(_sol([_e(10.0, FUERTE), _e(10.0, DEBIL)]))
    assert r.valor["estado_verificacion"] == "cumple" and r.valor["cumple"] is True
    assert r.valor["individual"]["estrato_punta_gobierna"] == 1
    assert any("más débil" in a for a in r.advertencias)


def test_contrato_no_cumple_sigue_siendo_concluyente():
    r = pilotes_contrato(_sol([_e(10.0, FUERTE)], reaccion=1e5))
    assert r.valor["estado_verificacion"] == "no_cumple" and r.valor["cumple"] is False
