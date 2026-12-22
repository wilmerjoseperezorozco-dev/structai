"""#1324: chorro libre sobre placas y álabes."""
import math

import pytest
from pydantic import ValidationError

from motor_fluidos import PropiedadesFluido, SolicitudChorro, chorro_contrato

AGUA = PropiedadesFluido(densidad_kg_m3=1000, viscosidad_dinamica_pa_s=1e-3, fuente_propiedades="caso")
A = math.pi * 0.05 ** 2 / 4


def _c(**kw):
    base = dict(propiedades=AGUA, solido="placa", diametro_chorro_m=0.05, velocidad_chorro_m_s=20, velocidad_solido_m_s=0,
                serie=False)
    base |= dict(angulo_placa_grados=90) if kw.get("solido", "placa") == "placa" else dict(relacion_velocidad_salida=1.0)
    return chorro_contrato(SolicitudChorro(**{**base, **kw})).valor


def test_placa_perpendicular_fija():
    """F = ρAV² = 1000·0,0019635·400 = 785,4 N; el caudal se divide por la mitad."""
    v = _c()
    assert v.fuerza_sobre_solido_x_n == pytest.approx(785.398, abs=1e-3) and abs(v.fuerza_sobre_solido_y_n) < 1e-9
    assert v.reaccion_x_n == -v.fuerza_sobre_solido_x_n and v.rendimiento is None and v.potencia_w == 0
    assert v.salidas[0].caudal_masico_kg_s == pytest.approx(v.salidas[1].caudal_masico_kg_s)


def test_placa_inclinada():
    """θ = 60°: F = ρAV²·sen 60° normal a la placa; caudales 75 % y 25 %."""
    v = _c(angulo_placa_grados=60)
    F = 1000 * A * 400 * math.sin(math.radians(60))
    assert v.fuerza_sobre_solido_n == pytest.approx(F)
    assert v.fuerza_sobre_solido_x_n * 0.5 + v.fuerza_sobre_solido_y_n * math.sqrt(3) / 2 == pytest.approx(0, abs=1e-9)
    m = [x.caudal_masico_kg_s for x in v.salidas]
    assert m[0] / sum(m) == pytest.approx(0.75)


def test_placa_movil():
    """u = 8: w = 12. Una placa: F = ρA·12² = 282,7 N; serie: F = ρA·20·12 = 471,2 N."""
    assert _c(velocidad_solido_m_s=8).fuerza_sobre_solido_x_n == pytest.approx(1000 * A * 144)
    assert _c(velocidad_solido_m_s=8, serie=True).fuerza_sobre_solido_x_n == pytest.approx(1000 * A * 240)


def test_alabe():
    """Giro de 180° sin fricción: el doble que la placa. Giro de 90°: Fx = Fy en magnitud."""
    assert _c(solido="alabe", angulo_desvio_grados=180).fuerza_sobre_solido_x_n == pytest.approx(2 * 785.398, abs=2e-3)
    v = _c(solido="alabe", angulo_desvio_grados=90)
    assert v.fuerza_sobre_solido_x_n == pytest.approx(-v.fuerza_sobre_solido_y_n)


def test_rueda_pelton_ideal():
    """Serie, β = 180°, k = 1: rendimiento máximo 1 en u = V/2, con salida absoluta nula. Con k = 0,9 y β = 165° en
    u = V/2: η = (1 + 0,9·cos 15°)/2."""
    r = {u: _c(solido="alabe", angulo_desvio_grados=180, serie=True, velocidad_solido_m_s=u).rendimiento for u in (8, 10, 12)}
    assert r[10] == pytest.approx(1) and r[8] == pytest.approx(r[12]) and r[8] < 1
    v = _c(solido="alabe", angulo_desvio_grados=180, serie=True, velocidad_solido_m_s=10)
    assert v.salidas[0].velocidad_absoluta_x_m_s == pytest.approx(0, abs=1e-12)
    v = _c(solido="alabe", angulo_desvio_grados=165, relacion_velocidad_salida=0.9, serie=True, velocidad_solido_m_s=10)
    assert v.rendimiento == pytest.approx((1 + 0.9 * math.cos(math.radians(15))) / 2) and v.potencia_disipada_w > 0


def test_abstenciones():
    with pytest.raises(ValueError, match="no lo alcanza"):
        _c(velocidad_solido_m_s=20)
    for mal in (dict(serie=True), dict(angulo_placa_grados=None), dict(angulo_desvio_grados=90.0),
                dict(solido="alabe"), dict(solido="alabe", angulo_desvio_grados=90, angulo_placa_grados=90)):
        with pytest.raises(ValidationError):
            _c(**mal)
