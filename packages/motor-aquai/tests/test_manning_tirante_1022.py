"""#1022 (auditoría #933): límite de tirante acotado y estados de selección separados en Manning.
También: si el usuario fija el diámetro, la salida reporta ese tubo y no lo cambia por el máximo del catálogo."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src.manning import DIAMETROS_SANEAMIENTO_MM, calcular_manning
from src.schemas_hidraulica_avanzada import ManningRequest, MaterialTuberia

BASE = dict(caudal_diseno_ls=15.0, pendiente_m_m=0.01, material=MaterialTuberia.PVC)


@pytest.mark.parametrize("x", [0.0, -0.1, 1.0, 1.5, math.inf, math.nan, True])
def test_relacion_tirante_fuera_de_dominio_se_rechaza(x):
    with pytest.raises(ValidationError):
        ManningRequest(**BASE, relacion_tirante_max=x)


@pytest.mark.parametrize("x", [1e-6, 0.5, 0.75, 0.9999])
def test_relacion_tirante_en_dominio_se_acepta(x):
    ManningRequest(**BASE, relacion_tirante_max=x)


def test_por_defecto_075_sin_advertencia_de_limite():
    r = calcular_manning(ManningRequest(**BASE))
    assert r.estado_seleccion == "cumple_capacidad_y_tirante"
    assert r.cumple_tirante and r.relacion_tirante_d_D <= 0.75
    assert not any("relacion_tirante_max" in a for a in r.advertencias)


@pytest.mark.parametrize("x, advierte", [(0.75, False), (0.7501, True), (0.85, True)])
def test_relajar_por_encima_de_075_queda_advertido(x, advierte):
    r = calcular_manning(ManningRequest(**BASE, relacion_tirante_max=x))
    assert any("supera el 0.75" in a for a in r.advertencias) is advierte


def test_sin_diametro_que_cumpla_tirante_no_se_reporta_como_falta_de_capacidad():
    r = calcular_manning(ManningRequest(**BASE, relacion_tirante_max=0.01))
    assert r.estado_seleccion == "sin_diametro_que_cumpla_tirante"
    assert r.relacion_q_qf <= 1.0 and not r.cumple_tirante
    assert not any("supera la capacidad" in a for a in r.advertencias)
    assert any(a.startswith("Ningún diámetro del catálogo cumple d/D ≤ 0.01") for a in r.advertencias)


def test_capacidad_insuficiente_del_diametro_maximo():
    r = calcular_manning(ManningRequest(**{**BASE, "caudal_diseno_ls": 1e6}))
    assert r.estado_seleccion == "capacidad_insuficiente"
    assert r.diametro_nominal_mm == DIAMETROS_SANEAMIENTO_MM[-1]
    assert r.relacion_q_qf > 1.0
    assert any("diámetro máximo disponible" in a for a in r.advertencias)


def test_diametro_pedido_insuficiente_se_reporta_ese_diametro():
    r = calcular_manning(ManningRequest(**{**BASE, "caudal_diseno_ls": 500.0}, diametro_nominal_mm=200))
    assert r.diametro_nominal_mm == 200
    assert r.estado_seleccion == "capacidad_insuficiente"
    assert any("diámetro pedido" in a for a in r.advertencias)
    # #818: antes la lámina y la velocidad salían de otro caudal (0,99·Qf) y contradecían Q/Qf
    assert r.relacion_tirante_d_D == 1.0 and not r.cumple_tirante
    area = math.pi * (r.diametro_interno_mm / 1000) ** 2 / 4
    assert r.velocidad_real_ms == pytest.approx(0.5 / area, rel=1e-2)


def test_diametro_pedido_con_capacidad_pero_tirante_excedido():
    r = calcular_manning(ManningRequest(**BASE, diametro_nominal_mm=200, relacion_tirante_max=0.05))
    assert r.diametro_nominal_mm == 200
    assert r.estado_seleccion == "sin_diametro_que_cumpla_tirante"
    assert any(a.startswith("El diámetro pedido no cumple d/D ≤ 0.05") for a in r.advertencias)


@pytest.mark.parametrize("campo", ["caudal_diseno_ls", "pendiente_m_m"])
@pytest.mark.parametrize("valor", [True, math.inf, math.nan])
def test_otros_campos_rechazan_booleanos_y_no_finitos(campo, valor):
    with pytest.raises(ValidationError):
        ManningRequest(**{**BASE, campo: valor})


def test_tope_075_se_cita_como_criterio_heredado_no_como_norma_vigente():
    """Decisión de Wilmer 2026-12-10: 0,75 por defecto, mayores con advertencia; la cita no lo presenta como vigente."""
    r = calcular_manning(ManningRequest(**BASE, relacion_tirante_max=0.85))
    aviso = next(a for a in r.advertencias if "supera el 0.75" in a)
    assert "heredado" in aviso and "derogada" in aviso and "no norma vigente" in aviso


# ── #1058: un solo estado de velocidad máxima ────────────────────────────────────────────────────────────────────
def test_concreto_reforzado_sobre_5_ms_sin_excepcion_no_cumple():
    r = calcular_manning(ManningRequest(caudal_diseno_ls=100.0, pendiente_m_m=0.2, material=MaterialTuberia.CONCRETO_REFORZADO,
                                        diametro_nominal_mm=250))
    assert 5.0 < r.velocidad_real_ms <= 6.0
    assert r.verificaciones_normativas[0].estado == "no_cumple"
    assert r.cumple_velocidad_max is False
    assert any("Art. 142" in a for a in r.advertencias)


def test_concreto_reforzado_con_excepcion_por_pendiente_no_se_contradice():
    r = calcular_manning(ManningRequest(caudal_diseno_ls=100.0, pendiente_m_m=0.2, material=MaterialTuberia.CONCRETO_REFORZADO,
                                        pendiente_terreno_m_m=0.4))
    assert r.verificaciones_normativas[0].estado == "requiere_criterio"
    assert r.cumple_velocidad_max is True


def test_elige_el_diametro_que_tambien_respeta_la_velocidad_818():
    """Con 300 mm alcanzan capacidad y tirante, pero V pasa de 3 m/s: hay un comercial mayor que cumple todo."""
    base = dict(caudal_diseno_ls=125.0, pendiente_m_m=0.027, material=MaterialTuberia.PVC)
    r = calcular_manning(ManningRequest(**base))
    assert r.diametro_nominal_mm > 300 and r.cumple_velocidad_max and any("Con 300 mm" in a for a in r.advertencias)
    fijo = calcular_manning(ManningRequest(**base, diametro_nominal_mm=300))        # el pedido no se cambia
    assert fijo.diametro_nominal_mm == 300 and not fijo.cumple_velocidad_max


def test_si_ningun_diametro_respeta_la_velocidad_queda_el_menor_y_lo_dice_818():
    r = calcular_manning(ManningRequest(caudal_diseno_ls=125.0, pendiente_m_m=0.3, material=MaterialTuberia.PVC))
    assert r.diametro_nominal_mm == 200 and not r.cumple_velocidad_max and any("Velocidad" in a for a in r.advertencias)
