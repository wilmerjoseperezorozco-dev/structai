"""El código DANE y el nombre deben ser del mismo municipio también en a4.buscar (#135)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "contrato-motor"))

import pytest

from src import a4


def test_buscar_rechaza_codigo_y_nombre_de_sitios_distintos():
    with pytest.raises(a4.MunicipioNoEncontrado, match="corrija"):
        a4.buscar(municipio="Pereira", departamento="Risaralda", codigo="08001")
    with pytest.raises(a4.MunicipioNoEncontrado, match="corrija"):
        a4.buscar(departamento="Antioquia", codigo="11001")


def test_el_alias_de_bogota_tambien_se_coteja_con_el_departamento():
    from src.espectro import EspectroRequest, espectro_diseno
    from src.sismica import zona_sismica
    with pytest.raises(ValueError, match="corrija"):
        espectro_diseno(EspectroRequest(municipio="Bogotá", departamento="Antioquia", perfil_suelo="D", grupo_uso="I"))
    assert "corrija" in zona_sismica(departamento="Antioquia", municipio="Bogotá")["error"]
    for dep in (None, "Cundinamarca", "Bogotá D.C."):
        assert zona_sismica(departamento=dep, municipio="Bogotá")["codigo_dane"] == "11001"


def test_buscar_admite_identidad_coherente():
    assert a4.buscar(codigo="08001")["municipio"].startswith("Barranquilla")
    assert a4.buscar(municipio="Barranquilla", departamento="Atlántico", codigo="08001")["codigo"] == "08001"
    assert a4.buscar(municipio="Bogotá", departamento="Cundinamarca", codigo="11001")["codigo"] == "11001"
