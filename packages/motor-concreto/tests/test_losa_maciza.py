"""Losa maciza en una dirección (#445 F3a). Criterios preregistrados en el issue antes de implementar.

1. Dos losas a mano (3 vanos con viga de borde; 1 vano simple): momentos, As y separaciones ≤ 0,5 %.
2. 300 losas aleatorias factibles: φMn ≥ Mu, separaciones dentro de límites, As ≥ As mínima, cortante consistente.
3. Fuera del dominio del método: no se calcula y se explica.
Pendiente declarado: ≥ 6 ejemplos resueltos de textos públicos.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import schemas_salida as sal
from src.losa_maciza import SolicitudLosaUnaDireccion, losa_una_direccion

BASE = dict(apoyo_extremo="viga_borde", carga_muerta_adicional_kn_m2=1.5, carga_viva_kn_m2=1.8, fc_mpa=21, fy_mpa=420)


def _as_req(mu_knm, d, fc=21, fy=420):
    """Whitney por franja de 1 m, despejado a mano: Mu = 0,9·As·fy·(d − As·fy/(2·0,85·fc·1000))."""
    k = fy / (2 * 0.85 * fc * 1000)
    # 0,9·fy·k·As² − 0,9·fy·d·As + Mu = 0  →  raíz menor
    a2, a1, a0 = 0.9 * fy * k, -0.9 * fy * d, mu_knm * 1e6
    return (-a1 - math.sqrt(a1 * a1 - 4 * a2 * a0)) / (2 * a2)


def test_tres_vanos_viga_de_borde_a_mano():
    r = losa_una_direccion(SolicitudLosaUnaDireccion(luces_libres_m=[4.0, 4.0, 4.0], **BASE))
    v = r.valor
    # Espesor: ℓcc = 4,3 m; vanos extremos ℓ/24 = 179,2 mm → 180 mm
    assert v.espesor_mm == 180 and v.espesor_minimo_tabla_mm == pytest.approx(4300 / 24)
    d_carga = 23.52 * 0.18 + 1.5
    wu = max(1.4 * d_carga, 1.2 * d_carga + 1.6 * 1.8)
    assert v.wu_kn_m2 == pytest.approx(wu)
    esperados = {"apoyo 1 (exterior), negativo": 24, "apoyo 2 (interior), negativo": 10,
                 "apoyo 3 (interior), negativo": 10, "apoyo 4 (exterior), negativo": 24,
                 "vano 1, positivo": 14, "vano 2, positivo": 16, "vano 3, positivo": 14}
    sec = {x.ubicacion: x for x in v.secciones}
    assert set(sec) == set(esperados)
    as_min = 0.0018 * 1000 * 180
    for ubic, den in esperados.items():
        x = sec[ubic]
        mu = wu * 16 / den
        assert x.mu_kn_m_por_m == pytest.approx(mu, rel=0.005)
        d = 180 - 20 - {"3": 9.5, "4": 12.7}[x.barra] / 2
        assert x.as_requerida_mm2_m == pytest.approx(_as_req(mu, d), rel=0.005)
        a_barra = math.pi / 4 * {"3": 9.5, "4": 12.7}[x.barra] ** 2
        s_esperada = min(math.floor(a_barra * 1000 / max(x.as_requerida_mm2_m, as_min) / 10) * 10, 300, 450)
        assert x.separacion_mm == s_esperada
    cort = {c.ubicacion: c for c in v.cortantes}
    assert cort["vano 1, cara derecha"].vu_kn_por_m == pytest.approx(1.15 * wu * 4 / 2)
    assert cort["vano 2, cara izquierda"].vu_kn_por_m == pytest.approx(wu * 4 / 2)
    assert v.factible


def test_vano_simple_a_mano():
    s = SolicitudLosaUnaDireccion(luces_libres_m=[3.0], **{**BASE, "apoyo_extremo": "simple"})
    v = losa_una_direccion(s).valor
    assert v.espesor_mm == 170  # ℓcc = 3,3 m, ℓ/20 = 165 mm
    wu = max(1.4 * (23.52 * 0.17 + 1.5), 1.2 * (23.52 * 0.17 + 1.5) + 1.6 * 1.8)
    x = v.secciones[0]
    assert x.mu_kn_m_por_m == pytest.approx(wu * 3.17 ** 2 / 8, rel=0.005)
    assert len(v.secciones) == 1 and v.factible


def test_propiedades_300_losas():
    rnd = random.Random(4451)
    factibles = 0
    for _ in range(300):
        n = rnd.randint(1, 6)
        base = rnd.uniform(2.0, 6.0)
        ln = [round(base * rnd.uniform(0.92, 1.08), 2) for _ in range(n)]
        s = SolicitudLosaUnaDireccion(
            luces_libres_m=ln, apoyo_extremo="simple" if n == 1 else rnd.choice(["simple", "viga_borde", "columna"]),
            carga_muerta_adicional_kn_m2=rnd.uniform(1, 4), carga_viva_kn_m2=rnd.uniform(1.8, 6),
            fc_mpa=rnd.choice([21, 24.5, 28]), fy_mpa=420, espesor_mm=rnd.choice([None, None, 120, 150, 200]))
        v = losa_una_direccion(s).valor
        if v.metodo == "no aplica":
            continue
        h = v.espesor_mm
        for x in v.secciones:
            if x.phi_mn_kn_m_por_m is None:
                continue
            assert x.phi_mn_kn_m_por_m >= x.mu_kn_m_por_m - 1e-9
            assert x.separacion_mm <= min(3 * h, 450) and x.separacion_mm >= 50
            assert x.as_provista_mm2_m >= x.as_minima_mm2_m - 1e-9
        assert all(c.cumple == (c.vu_kn_por_m <= c.phi_vc_kn_por_m) for c in v.cortantes)
        rt = v.refuerzo_retraccion
        assert rt.separacion_mm <= min(5 * h, 450) and rt.as_provista_mm2_m >= rt.as_mm2_m - 1e-9
        factibles += v.factible
    assert factibles > 100


@pytest.mark.parametrize("cambio,texto", [
    (dict(luces_libres_m=[3.0, 4.0]), "razón 1.33"),
    (dict(luces_libres_m=[4.0, 4.0], carga_viva_kn_m2=25), "3D"),
    (dict(luces_libres_m=[4.0]), "dos o más"),
])
def test_fuera_del_dominio_no_calcula(cambio, texto):
    r = losa_una_direccion(SolicitudLosaUnaDireccion(**{**BASE, **cambio}))
    assert not r.valor.factible and r.valor.metodo == "no aplica" and r.valor.secciones == []
    assert texto.replace(".", ",") in r.valor.motivo_no_factible or texto in r.valor.motivo_no_factible


def test_espesor_insuficiente_y_particiones_avisan():
    r = losa_una_direccion(SolicitudLosaUnaDireccion(luces_libres_m=[4.0, 4.0], espesor_mm=120, **BASE))
    assert any("menor que el mínimo" in a for a in r.advertencias) and r.en_borde_dominio
    r = losa_una_direccion(SolicitudLosaUnaDireccion(luces_libres_m=[4.0, 4.0], soporta_particiones_fragiles=True,
                                                     **BASE))
    assert any("losa-flecha" in a for a in r.advertencias)


@pytest.mark.parametrize("cambio", [
    dict(luces_libres_m=[0.2]), dict(luces_libres_m=[]), dict(fc_mpa=10), dict(barra="9"), dict(campo_nuevo=1),
    dict(apoyo_extremo="empotrado"),
])
def test_rechazos(cambio):
    with pytest.raises(ValidationError):
        SolicitudLosaUnaDireccion(**{**BASE, "luces_libres_m": [4.0, 4.0], **cambio})


def test_salida_tipada_rechaza_claves_no_declaradas():
    d = losa_una_direccion(SolicitudLosaUnaDireccion(luces_libres_m=[4.0, 4.0], **BASE)).model_dump()
    d["valor"]["secciones"][0]["campo_nuevo"] = 1
    with pytest.raises(ValidationError):
        sal.ResultadoLosaUnaDireccion.model_validate(d)


def test_particiones_fragiles_no_dan_factible_global_713():
    """#713: flexión y cortante cumplen, pero C.9.5.2.1 exige calcular deflexiones que el motor aún no calcula."""
    v = losa_una_direccion(SolicitudLosaUnaDireccion(luces_libres_m=[4.0, 4.0, 4.0], soporta_particiones_fragiles=True,
                                                     **BASE)).valor
    assert v.factible_resistencia is True
    assert v.estado_deflexion == "pendiente" and v.factible is False
    assert "Deflexión pendiente" in v.motivo_no_factible


def test_espesor_bajo_tabla_no_da_factible_global_713():
    v = losa_una_direccion(SolicitudLosaUnaDireccion(luces_libres_m=[4.0, 4.0, 4.0],
                                                     **{**BASE, "espesor_mm": 160})).valor
    assert v.espesor_minimo_tabla_mm > 160
    assert v.estado_deflexion == "pendiente" and v.factible is False
    assert v.factible_resistencia is True                   # 160 mm resiste; lo pendiente es el servicio


def test_espesor_de_tabla_mantiene_factible_713():
    v = losa_una_direccion(SolicitudLosaUnaDireccion(luces_libres_m=[4.0, 4.0, 4.0], **BASE)).valor
    assert v.estado_deflexion == "cumple_por_espesor_minimo" and v.factible and v.factible_resistencia
