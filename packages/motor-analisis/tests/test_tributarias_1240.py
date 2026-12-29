"""#1240 punto 7: cargas de piso trasladadas al pórtico por áreas aferentes."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src.contrato_tributarias import SolicitudTributarias, tributarias_contrato  # noqa: E402

E, A, I = 2e8, 1e-2, 1e-4
EL = lambda i, j: dict(i=i, j=j, E=E, A=A, I=I)  # noqa: E731
PORTICO = dict(nodos=[(0, 0), (0, 3), (6, 3), (6, 0)], elementos=[EL(0, 1), EL(1, 2), EL(3, 2)],
               apoyos={0: (True, True, True), 3: (True, True, True)})
CARGAS = dict(muerta_kn_m2=5, viva_kn_m2=2, origen="caso de prueba")


def trib(**kw):
    return tributarias_contrato(SolicitudTributarias(**{**PORTICO, "cargas": CARGAS, **kw})).valor


def test_una_direccion_y_combinaciones():
    """Ancho 4 m: wD = 20 + 3 (peso propio) = 23, wL = 8; 1,4D = 32,2; 1,2D + 1,6L = 27,6 + 12,8 = 40,4 kN/m."""
    v = trib(tributarias=[dict(elemento=1, reparto="una_direccion", ancho_aferente_m=4, lineal_muerta_kn_m=3,
                               descripcion_lineal="viga 0,25 × 0,5 m")])
    a = v.aportes[0]
    assert a.muerta_kn_m == pytest.approx(23) and a.viva_kn_m == pytest.approx(8) and a.area_aferente_m2 == pytest.approx(24)
    c14, c1216 = v.combinaciones
    assert c14.caso.uniformes[1] == pytest.approx(32.2) and c1216.caso.uniformes[1] == pytest.approx(40.4)
    assert c1216.reaccion_vertical_total_kn == pytest.approx(40.4 * 6) and c1216.residuo < 1e-10
    assert any("viga 0,25" in x for x in a.traza)


def test_dos_direcciones_triangulo_y_criterios():
    """Panel 6 × 6 a cada lado, viga en el lado corto: área 2·9 = 18 m². Momento real (D) 2·9·5 = 90; con la uniforme
    de igual carga 5·18/6 = 15 kN/m → 67,5 (subestima); con igual momento w = 8·90/36 = 20 kN/m."""
    pan = [dict(lado_corto_m=6, lado_largo_m=6, viga_en="lado_corto")] * 2
    v = trib(tributarias=[dict(elemento=1, reparto="dos_direcciones", paneles=pan)],
             equivalente_dos_direcciones="carga_total")
    a = v.aportes[0]
    assert a.area_aferente_m2 == pytest.approx(18) and a.muerta_kn_m == pytest.approx(15)
    assert a.momento_simple_real_d_knm == pytest.approx(90) and a.momento_simple_uniforme_d_knm == pytest.approx(67.5)
    assert any("SUBESTIMA" in x for x in tributarias_contrato(SolicitudTributarias(
        **PORTICO, cargas=CARGAS, tributarias=[dict(elemento=1, reparto="dos_direcciones", paneles=pan)],
        equivalente_dos_direcciones="carga_total")).advertencias)
    m = trib(tributarias=[dict(elemento=1, reparto="dos_direcciones", paneles=pan)], equivalente_dos_direcciones="momento")
    assert m.aportes[0].muerta_kn_m == pytest.approx(20)
    assert m.aportes[0].momento_simple_uniforme_d_knm == pytest.approx(90)


def test_trapecio_en_lado_largo():
    """Panel 4 × 6 con la viga en el lado largo (6 m): área 4·(12 − 4)/4 = 8 m²; M = w0(3L² − 4c²)/24 con w0 = 2q, c = 2."""
    v = trib(tributarias=[dict(elemento=1, reparto="dos_direcciones",
                               paneles=[dict(lado_corto_m=4, lado_largo_m=6, viga_en="lado_largo")])],
             equivalente_dos_direcciones="carga_total")
    a = v.aportes[0]
    assert a.area_aferente_m2 == pytest.approx(8)
    assert a.momento_simple_real_d_knm == pytest.approx(10 * (3 * 36 - 16) / 24)


def test_rechazos():
    with pytest.raises(ValueError, match="no coincide con la longitud"):
        trib(tributarias=[dict(elemento=1, reparto="dos_direcciones",
                               paneles=[dict(lado_corto_m=5, lado_largo_m=6, viga_en="lado_corto")])],
             equivalente_dos_direcciones="carga_total")
    with pytest.raises(ValueError, match="vigas horizontales"):
        trib(tributarias=[dict(elemento=0, reparto="una_direccion", ancho_aferente_m=4)])
    with pytest.raises(ValidationError, match="equivalente_dos_direcciones"):
        SolicitudTributarias(**PORTICO, cargas=CARGAS, tributarias=[dict(
            elemento=1, reparto="dos_direcciones", paneles=[dict(lado_corto_m=6, lado_largo_m=6, viga_en="lado_corto")])])
    with pytest.raises(ValidationError, match="descripcion_lineal"):
        SolicitudTributarias(**PORTICO, cargas=CARGAS, tributarias=[dict(
            elemento=1, reparto="una_direccion", ancho_aferente_m=4, lineal_muerta_kn_m=3)])


def test_advierte_la_direccion_de_la_losa():
    """C.13.1.6: 2,5 × 6 m trabaja en una dirección; 4 × 6 m, en dos; el reparto en una dirección pide su justificación."""
    def avisos(**kw):
        return " ".join(tributarias_contrato(SolicitudTributarias(**{**PORTICO, "cargas": CARGAS, **kw})).advertencias)

    def panel(a):
        return dict(tributarias=[dict(elemento=1, reparto="dos_direcciones", paneles=[dict(lado_corto_m=a, lado_largo_m=6, viga_en="lado_largo")])],
                    equivalente_dos_direcciones="carga_total")
    assert "C.13.1.6.2" in avisos(**panel(2.5)) and "C.13.1.6" not in avisos(**panel(4))
    assert "C.13.1.6" in avisos(tributarias=[dict(elemento=1, reparto="una_direccion", ancho_aferente_m=4)])
