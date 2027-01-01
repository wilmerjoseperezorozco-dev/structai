"""#1519: el proyecto parte de la losa y el uso (kN/m²), no de una carga de viga ya calculada."""
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ.parent / "contrato-motor"))

from dag_proyecto import Orquestador  # noqa: E402
from dag_proyecto.motores import SolicitudProyectoEstructural, nodos_estructurales  # noqa: E402

BASE = dict(
    luces_m=[6.0], alturas_piso_m=[3.0], calidad_concreto="3000", fy_mpa=420.0, recubrimiento_mm=40.0, municipio="Pereira",
    departamento="Risaralda", perfil_suelo="D", grupo_uso="I", capacidad="DES", columnas_mm=[400.0, 500.0], b_mm=[300.0, 350.0],
    h_mm=[500.0, 600.0], E_mpa=21000.0, q_adm_kpa=250.0, profundidad_desplante_m=1.5, peso_unitario_relleno_kn_m3=17.0,
    asentamiento_max_mm=25.0, ks_kn_m3=None, fc_mpa=21.0)
AVALUO = dict(losa=dict(tipo="maciza", espesor_mm=120), uso="residencial.cuartos_privados_y_corredores",
              elementos=[dict(descripcion="Acabados", carga_kn_m2=1.5, fuente="caso de prueba")],
              no_estructurales=dict(modo="minimos_alternativos", ocupacion="residencial.fachada_particiones_mamposteria", altura_entre_pisos_m=2.6))
UNA = dict(avaluo=AVALUO, reparto="una_direccion", separaciones_m=[4.0, 5.0])


def correr(**kw):
    s = SolicitudProyectoEstructural(**{**BASE, **kw}).model_dump()
    return Orquestador(nodos_estructurales(s["cargas_piso"] is not None), "NSR-10").ejecutar(s)


def test_una_direccion_contra_la_cuenta_a_mano_y_contra_la_ruta_directa():
    a = correr(cargas_piso=UNA)
    v = a["cargas"].resultado["valor"]
    assert v["carga_muerta_piso_kn_m2"] == pytest.approx(sum(x["carga_kn_m2"] for x in v["partidas_muerta"]), abs=1e-5)
    assert v["carga_viva_piso_kn_m2"] == 1.8                                     # Tabla B.4.2.1-1, cuartos privados
    assert v["area_equivalente_por_metro_m"] == pytest.approx(4.5)               # medias luces: 4/2 + 5/2
    assert v["carga_muerta_kn_m"] == pytest.approx(4.5 * v["carga_muerta_piso_kn_m2"]) and v["carga_viva_kn_m"] == pytest.approx(8.1)
    assert list(a) == ["cargas", "orquestador", "analisis", "zapata"]
    assert a["orquestador"].entradas == (a["cargas"].id,) and a["cargas"].id in a["analisis"].entradas
    b = correr(carga_muerta_kn_m=v["carga_muerta_kn_m"], carga_viva_kn_m=v["carga_viva_kn_m"])      # cada motor con el número ya hecho
    for n in ("orquestador", "analisis", "zapata"):
        assert a[n].resultado == b[n].resultado
    assert a["analisis"].resultado["valor"]["reaccion_base_max_kn"]["L"] == pytest.approx(8.1 * 6 / 2)


def test_dos_direcciones_panel_cuadrado_y_rectangular():
    """Cuadrado 6 × 6 a un lado: triángulo con pico q·3; uniforme de igual momento w = 2/3 · 3q = 2q.
    Viga de 6 m con pórtico vecino a 4 m: trapecio w0 = 2q, c = 2; M = w0(3·36 − 4·4)/24 = 92q/12 → w = 8M/36 = 1,7037q."""
    v = correr(cargas_piso={**UNA, "reparto": "dos_direcciones", "separaciones_m": [6.0]})["cargas"].resultado["valor"]
    assert v["area_equivalente_por_metro_m"] == pytest.approx(2.0)
    r = correr(cargas_piso={**UNA, "reparto": "dos_direcciones", "separaciones_m": [4.0]})["cargas"].resultado
    assert r["valor"]["area_equivalente_por_metro_m"] == pytest.approx(8 * (92 / 12) / 36)
    assert any("masa sísmica" in x for x in r["advertencias"])


def test_luces_que_dan_cargas_distintas_no_se_promedian():
    with pytest.raises(ValueError, match="No se promedia"):
        correr(luces_m=[4.0, 7.0], cargas_piso={**UNA, "reparto": "dos_direcciones", "separaciones_m": [6.0]})
    assert correr(luces_m=[5.0, 6.0], cargas_piso=UNA)["cargas"].resultado["valor"]["area_equivalente_por_metro_m"] == pytest.approx(4.5)


def test_muros_sobre_la_viga_se_suman_una_vez():
    sin, con = (correr(cargas_piso={**UNA, **m})["cargas"].resultado["valor"]["carga_muerta_kn_m"]
                for m in ({}, dict(muros_sobre_viga_kn_m=6.0, descripcion_muros="Muro de fachada")))
    assert con - sin == pytest.approx(6.0)


@pytest.mark.parametrize("cambio,mensaje", [
    (dict(muros_sobre_viga_kn_m=3.5, descripcion_muros="Peso propio de la viga"), "dos veces"),
    (dict(avaluo={**AVALUO, "elementos": [dict(descripcion="peso propio vigas", carga_kn_m2=1, fuente="memoria")]}), "dos veces"),
    (dict(muros_sobre_viga_kn_m=3.5), "van juntos"),
    (dict(avaluo={**AVALUO, "reduccion": dict(area_influencia_m2=100, pisos_soportados=1)}), "sin reducir"),
    (dict(avaluo={**AVALUO, "pisos_edificio": 8}), "sin reducir"),
    (dict(separaciones_m=[True]), None), (dict(separaciones_m=[0]), None), (dict(separaciones_m=[]), None), (dict(otra=1), None)])
def test_lo_que_se_contaria_mal_se_rechaza(cambio, mensaje):
    with pytest.raises(ValidationError, match=mensaje):
        SolicitudProyectoEstructural(**BASE, cargas_piso={**UNA, **cambio})


@pytest.mark.parametrize("cargas,mensaje", [
    ({}, "Falta carga_muerta_kn_m"), (dict(carga_muerta_kn_m=20.0), "Falta carga_viva_kn_m"),
    (dict(carga_muerta_kn_m=20.0, carga_viva_kn_m=5.0, cargas_piso=UNA), "no las dos"), (dict(carga_viva_kn_m=5.0, cargas_piso=UNA), "no las dos")])
def test_una_sola_fuente_de_carga(cargas, mensaje):
    with pytest.raises(ValidationError, match=mensaje):
        SolicitudProyectoEstructural(**BASE, **cargas)


def test_cambiar_el_acabado_recalcula_todo_y_cambiar_el_suelo_no():
    s = SolicitudProyectoEstructural(**BASE, cargas_piso=UNA).model_dump()
    o = Orquestador(nodos_estructurales(True), "NSR-10")
    a = o.ejecutar(s)
    b = o.ejecutar({**s, "q_adm_kpa": 300.0})
    assert b["cargas"].id == a["cargas"].id and b["analisis"].id == a["analisis"].id and b["zapata"].id != a["zapata"].id
    otro = SolicitudProyectoEstructural(**BASE, cargas_piso={**UNA, "avaluo": {**AVALUO, "elementos": []}}).model_dump()
    c = o.ejecutar(otro)
    assert all(c[n].id != b[n].id for n in c)
    assert c["analisis"].resultado["valor"]["reaccion_base_max_kn"]["D"] < b["analisis"].resultado["valor"]["reaccion_base_max_kn"]["D"]
