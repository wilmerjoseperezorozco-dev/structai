"""Cadena del edificio desde el avalúo de cargas: piso (kN/m²) → viga (kN/m) → diseño → análisis → zapata (#1519, #1520).

Cada eslabón se compara con la cuenta a mano o con correr el motor aparte. Por aquí pasan tres unidades (kN/m², kN/m y kN): un factor
olvidado entre motores no lo ve ninguna prueba de un motor suelto."""
import importlib
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ.parent / "contrato-motor"))

from dag_proyecto import Orquestador, motores  # noqa: E402
from dag_proyecto.motores import nodos_estructurales  # noqa: E402

LUZ, ANCHO = 6.0, 4.0
AVALUO = dict(losa=dict(tipo="maciza", espesor_mm=120),
              no_estructurales=dict(modo="minimos_alternativos", ocupacion="residencial.fachada_particiones_mamposteria", altura_entre_pisos_m=2.6),
              uso="residencial.cuartos_privados_y_corredores")
RESTO = dict(
    luces_m=[LUZ], alturas_piso_m=[3.0], calidad_concreto="3000", fy_mpa=420.0, recubrimiento_mm=40.0, municipio="Pereira",
    departamento="Risaralda", codigo_dane=None, perfil_suelo="D", grupo_uso="I", capacidad="DES", deposito_o_bodega=None,
    columnas_mm=[400.0, 500.0], b_mm=[300.0, 350.0], h_mm=[500.0, 600.0], E_mpa=21000.0, q_adm_kpa=250.0, profundidad_desplante_m=1.5,
    peso_unitario_relleno_kn_m3=17.0, asentamiento_max_mm=25.0, ks_kn_m3=None, fc_mpa=21.0)


def _avaluo():
    motores._cargar("motor-cargas", "motor_cargas")
    return importlib.import_module("motor_cargas.avaluo").avaluo(importlib.import_module("motor_cargas.solicitudes").SolicitudAvaluo(**AVALUO)).valor


def _a_la_viga(v, **lineal):
    motores._cargar("motor-analisis", "motor_analisis")
    t = importlib.import_module("motor_analisis.contrato_tributarias")
    el = lambda i, j: dict(i=i, j=j, E=2.1e7, A=0.16, I=2e-3)  # noqa: E731
    s = t.SolicitudTributarias(
        nodos=[(0, 0), (0, 3), (LUZ, 3), (LUZ, 0)], elementos=[el(0, 1), el(1, 2), el(3, 2)],
        apoyos={0: (True, True, True), 3: (True, True, True)},
        cargas=dict(muerta_kn_m2=v.carga_muerta_kn_m2, viva_kn_m2=v.carga_viva_kn_m2, origen="avalúo de motor-cargas"),
        tributarias=[dict(elemento=1, reparto="una_direccion", ancho_aferente_m=ANCHO, **lineal)])
    return t.tributarias_contrato(s).valor.aportes[0]


def _proyecto(a):
    return {**RESTO, "carga_muerta_kn_m": a.muerta_kn_m, "carga_viva_kn_m": a.viva_kn_m}


@pytest.mark.cadena("motor-cargas", "motor-analisis", "orquestador", "motor-analisis", "motor-concreto")
def test_del_avaluo_de_cargas_a_la_zapata():
    v = _avaluo()
    assert v.peso_propio_losa_kn_m2 == pytest.approx(0.12 * 23.52, abs=0.01)           # 2 400 kg/m³ · 9,8 m/s²
    a = _a_la_viga(v)
    assert a.muerta_kn_m == pytest.approx(v.carga_muerta_kn_m2 * ANCHO) and a.viva_kn_m == pytest.approx(v.carga_viva_kn_m2 * ANCHO)

    r = Orquestador(nodos_estructurales(), norma_version="NSR-10 (Decreto 926/2010)").ejecutar(_proyecto(a))
    reac, zap = r["analisis"].resultado["valor"]["reaccion_base_max_kn"], r["zapata"].resultado["valor"]
    assert reac["L"] == pytest.approx(v.carga_viva_kn_m2 * ANCHO * LUZ / 2, rel=1e-6)  # pórtico simétrico: media viga a cada columna
    assert reac["D"] > v.carga_muerta_kn_m2 * ANCHO * LUZ / 2                          # además baja el peso de viga y columna
    assert zap["P_serv_kn"] == pytest.approx(reac["D"] + reac["L"])
    assert zap["P_u_kn"] == pytest.approx(1.2 * reac["D"] + 1.6 * reac["L"])


def test_el_peso_propio_de_la_viga_no_se_suma_dos_veces():
    """El diseño suma el peso de la viga. Si el reparto también lo trae, entra dos veces: por eso la conexión es «adaptador»."""
    v = _avaluo()
    limpio, con_viga = _a_la_viga(v), _a_la_viga(v, lineal_muerta_kn_m=3.5, descripcion_lineal="peso propio de la viga")
    assert con_viga.muerta_kn_m - limpio.muerta_kn_m == pytest.approx(3.5)
    d = [Orquestador(nodos_estructurales(), norma_version="x").ejecutar({**_proyecto(a), "columnas_mm": [500.0], "b_mm": [350.0], "h_mm": [600.0]})
         ["analisis"].resultado["valor"]["reaccion_base_max_kn"]["D"] for a in (limpio, con_viga)]
    assert d[1] - d[0] == pytest.approx(3.5 * LUZ / 2, rel=1e-6)
