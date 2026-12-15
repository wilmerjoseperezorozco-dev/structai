"""#1047 / #1048: los proyectos del orquestador rechazan NaN, ±inf y booleanos antes de analizar."""
import dataclasses
import math

import pytest
from pydantic import ValidationError

from src.contrato_api import SolicitudDisenoIntegral
from src.diseno_edificio_3d import ProyectoEdificio3D, VientoB6
from src.diseno_portico import ProyectoPortico

NAN, INF = math.nan, math.inf

BASE3D = dict(luces_x_m=(5.0, 5.0), luces_y_m=(5.0,), alturas_piso_m=(3.0, 3.0), columnas_mm=(400.0, 400.0),
              vigas_mm=((300.0, 450.0), (300.0, 450.0)), carga_muerta_kpa=5.0, carga_viva_kpa=1.8, aa=0.15, av=0.2,
              perfil_suelo="D", grupo_uso="I", capacidad="DES")


def test_proyecto_3d_valido_se_construye():
    ProyectoEdificio3D(**BASE3D)


@pytest.mark.parametrize("campo,valor", [
    ("luces_x_m", (NAN, 5.0)), ("alturas_piso_m", (3.0, INF)), ("carga_viva_kpa", NAN), ("carga_muerta_kpa", True),
    ("aa", NAN), ("columnas_mm", (400.0, True)), ("vigas_mm", ((300.0, NAN), (300.0, 450.0))), ("fc_mpa", INF),
])
def test_proyecto_3d_rechaza_no_finitos_y_booleanos(campo, valor):
    with pytest.raises(ValueError, match=campo):
        ProyectoEdificio3D(**{**BASE3D, campo: valor})


@pytest.mark.parametrize("kw", [dict(v_m_s=INF), dict(v_m_s=True), dict(v_m_s=33.0, kzt=NAN), dict(v_m_s=33.0, amortiguamiento=NAN)])
def test_viento_rechaza_no_finitos_y_booleanos(kw):
    with pytest.raises(ValueError):
        VientoB6(**kw)


BASEP = dict(luces_m=(5.0, 5.0), alturas_piso_m=(3.0, 3.0), carga_muerta_kn_m=20.0, carga_viva_kn_m=8.0, capacidad="DES")


def test_portico_valido_se_construye():
    ProyectoPortico(**BASEP)


@pytest.mark.parametrize("campo,valor", [
    ("luces_m", (NAN,)), ("alturas_piso_m", (INF, 3.0)), ("luces_m", (0.0, 5.0)), ("alturas_piso_m", (-3.0, 3.0)),
    ("carga_muerta_kn_m", -1.0), ("carga_viva_kn_m", True), ("columna_mm", (400.0, NAN)), ("aa", 0.0),
    ("fuerzas_laterales_kn", (10.0,)), ("factor_deriva_fisurada", 0.0), ("preseleccion", True), ("luces_m", ()),
])
def test_portico_rechaza_entradas_no_fisicas(campo, valor):
    with pytest.raises(ValueError):
        ProyectoPortico(**{**BASEP, campo: valor})


SOL = dict(luces_m=[5.0], alturas_piso_m=[3.0], carga_muerta_kn_m=20.0, carga_viva_kn_m=8.0, calidad_concreto="3000",
           fy_mpa=420.0, recubrimiento_mm=40.0, capacidad="DES", perfil_suelo="D", grupo_uso="I",
           columnas_mm=[400.0], b_mm=[300.0], h_mm=[450.0])


@pytest.mark.parametrize("campo,valor", [
    ("luces_m", [NAN]), ("alturas_piso_m", [True]), ("b_mm", [0.0]), ("h_mm", [INF]), ("carga_viva_kn_m", True),
    ("fy_mpa", NAN), ("columnas_mm", [-400.0]),
])
def test_solicitud_integral_valida_cada_elemento(campo, valor):
    with pytest.raises(ValidationError):
        SolicitudDisenoIntegral(**{**SOL, campo: valor})


def test_solicitud_integral_valida_se_acepta():
    SolicitudDisenoIntegral(**SOL)
