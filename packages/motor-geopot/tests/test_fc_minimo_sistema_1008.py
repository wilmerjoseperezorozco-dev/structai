"""#1008: f'c mínimo por capacidad de disipación (C.5.1.1 / C.21.1.4.2 con su excepción), no por zona sola."""
import pytest

from src.lab_agregados import DisenoMezclaACI
from src.lab_concreto import AnalisisConcreto, fc_minimo_nsr10


@pytest.mark.parametrize("zona, cap, esperado, numeral", [
    ("BAJA", None, 17.0, "C.5.1.1"),            # DMI implícito, queda declarado
    ("BAJA", "DMI", 17.0, "C.5.1.1"),
    ("BAJA", "DMO", 21.0, "C.21.1.4.2"),        # antes 17: la zona baja ignoraba un sistema DMO elegido
    ("BAJA", "DES", 21.0, "C.21.1.4.2"),
    ("INTERMEDIA", None, 21.0, "C.21.1.4.2"),
    ("INTERMEDIA", "DES", 21.0, "C.21.1.4.2"),
    ("ALTA", None, 21.0, "C.21.1.4.2"),
])
def test_tabla_de_aplicabilidad(zona, cap, esperado, numeral):
    r = fc_minimo_nsr10(zona, cap)
    assert r["fc_min_MPa"] == esperado and r["numeral"] == numeral
    assert r["capacidad_declarada"] is (cap is not None)


def test_sin_capacidad_en_zona_baja_avisa_que_dmo_des_exige_21():
    assert "declare la capacidad" in fc_minimo_nsr10("BAJA")["motivo"]


@pytest.mark.parametrize("zona", ["INTERMEDIA", "ALTA"])
def test_excepcion_muros_de_carga_hasta_3_pisos(zona):
    r = fc_minimo_nsr10(zona, None, muros_carga_hasta_3_pisos=True)
    assert r["fc_min_MPa"] == 17.0 and "excepción de C.21.1.4.2" in r["numeral"]


@pytest.mark.parametrize("zona, cap", [("ALTA", "DMO"), ("ALTA", "DMI"), ("INTERMEDIA", "DMI")])
def test_capacidad_no_permitida_por_la_zona_falla(zona, cap):
    with pytest.raises(ValueError, match="Tabla A.3-3"):
        fc_minimo_nsr10(zona, cap)


def test_entradas_no_reconocidas():
    with pytest.raises(ValueError, match="Zona sísmica"):
        fc_minimo_nsr10("MEDIA")
    with pytest.raises(ValueError, match="Capacidad"):
        fc_minimo_nsr10("BAJA", "ESPECIAL")


def test_misma_regla_en_mezcla_y_en_ensayos():
    m = DisenoMezclaACI(fc_MPa=17.5, zona_sismica="BAJA", capacidad_disipacion="DMO").calcular()
    assert m["fc_diseno_MPa"] == 21.0 and "C.21.1.4.2" in m["nota_nsr10"]
    m2 = DisenoMezclaACI(fc_MPa=17.5, zona_sismica="ALTA", muros_carga_hasta_3_pisos=True).calcular()
    assert m2["fc_diseno_MPa"] == 17.5 and m2["criterio_fc_min"]["fc_min_MPa"] == 17.0
    a = AnalisisConcreto(fc_diseno_MPa=21.0, zona_sismica="BAJA", capacidad_disipacion="DES")
    assert a.verificar_conformidad()["fc_min_nsr10_MPa"] == 21.0
