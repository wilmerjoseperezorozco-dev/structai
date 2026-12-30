"""Lote 11 de la auditoría (#1243): secundaria coherente con la primaria, saturación, franja capilar y corte no drenado."""
import math
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from motor_suelos.consolidacion import SolicitudConsolidacion, resolver_consolidacion  # noqa: E402
from motor_suelos.contrato_api import perfil_contrato, trayectoria_contrato  # noqa: E402
from motor_suelos.fases import EntradaFases, resolver_fases  # noqa: E402
from motor_suelos.perfil import Estrato, SolicitudPerfil  # noqa: E402
from motor_suelos.trayectorias import SolicitudTrayectoria  # noqa: E402


def _con(**kw):
    base = dict(espesor_m=4.0, subcapas=1, indice_vacios_inicial=1.0, indice_compresion=0.3, indice_recompresion=0.05,
                esfuerzo_efectivo_inicial_superior_kn_m2=100, peso_especifico_sumergido_kn_m3=0, presion_preconsolidacion_superior_kn_m2=100,
                preconsolidacion="constante_ocr", incremento_superior_kn_m2=100, incremento_inferior_kn_m2=100,
                coeficiente_consolidacion_m2_s=1e-7, drenaje="doble", indice_compresion_secundaria=0.01, tiempo_servicio_s=1e9,
                fuente_datos="caso sintético")
    return resolver_consolidacion(SolicitudConsolidacion(**{**base, **kw}))


def test_la_secundaria_usa_el_mismo_espesor_de_solidos_que_la_primaria():
    r = _con()
    de = 0.01 * math.log10(1e9 / r.tiempo_95_s)
    assert r.asentamiento_secundario_m == pytest.approx(0.0269049, rel=1e-4)
    espesor_final_primaria = 4.0 - r.asentamiento_primario_m
    assert r.asentamiento_secundario_m == pytest.approx(de * espesor_final_primaria / (1 + r.indice_vacios_final))   # otra ruta
    # el asentamiento total sale de la e final: s/H = (e0 − e)/(1 + e0)
    assert r.asentamiento_total_m / 4.0 == pytest.approx((1.0 - (r.indice_vacios_final - de)) / 2.0)


def test_la_secundaria_no_agota_los_vacios():
    kw = dict(espesor_m=5.0, indice_vacios_inicial=0.5, indice_compresion=0.2, incremento_superior_kn_m2=20, incremento_inferior_kn_m2=20)
    with pytest.raises(ValueError, match="índice de vacíos bajaría"):
        _con(**kw, indice_compresion_secundaria=0.5, tiempo_servicio_s=1e10)
    assert _con(**kw, indice_compresion_secundaria=0.01, tiempo_servicio_s=1e10).asentamiento_secundario_m > 0


def test_saturacion_con_tolerancia_relativa():
    kw = dict(gravedad_especifica_solidos=2.7, peso_especifico_agua_kn_m3=9.81, fuente_datos="caso sintético")
    with pytest.raises(ValidationError, match="S>1"):
        EntradaFases(**kw, indice_vacios=1e-13, contenido_agua=1e-13)
    assert resolver_fases(EntradaFases(**kw, indice_vacios=0.81, contenido_agua=0.3)).saturacion == pytest.approx(1.0)


def test_corte_no_drenado_con_a_cero_no_dice_drenado():
    base = dict(angulo_friccion_grados=30, cohesion_kn_m2=0, esfuerzo_consolidacion_kn_m2=100, puntos=4, fuente_datos="caso sintético")
    nd = trayectoria_contrato(SolicitudTrayectoria(**base, condicion="no_drenado", skempton_a=0, skempton_b=1))
    d = trayectoria_contrato(SolicitudTrayectoria(**base, condicion="drenado"))
    assert "No drenado: Δu = B·A·Δσ1 = 0" in " ".join(nd.valor.pasos) and "Drenado: Δu = 0" in " ".join(d.valor.pasos)


def test_la_ecuacion_del_perfil_incluye_la_franja_capilar_solo_si_se_declara():
    est = (Estrato(espesor_m=8, peso_especifico_natural_kn_m3=18, peso_especifico_saturado_kn_m3=20, fuente_datos="caso sintético"),)
    base = dict(estratos=est, puntos_profundidad_m=(4.0,), profundidad_freatico_m=5.0, peso_especifico_agua_kn_m3=9.81,
                sobrecarga_superficie_kn_m2=0)
    con, sin = perfil_contrato(SolicitudPerfil(**base, altura_capilar_m=2.0)), perfil_contrato(SolicitudPerfil(**base))
    assert con.valor.puntos[0].presion_poros_kn_m2 == pytest.approx(-9.81) and "−γw·(zw − z)" in con.ecuacion
    assert sin.valor.puntos[0].presion_poros_kn_m2 == 0 and "capilar" not in sin.ecuacion
