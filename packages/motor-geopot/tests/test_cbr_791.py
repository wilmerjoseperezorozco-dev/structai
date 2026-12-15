"""#791, INV E-148-13 §9.2: el CBR de diseño es el de 2,54 mm; el de 5,08 mm solo se adopta si un ensayo repetido lo confirma."""
import pytest

from src.lab_suelos import EnsayoCBR

P254, P508 = EnsayoCBR.PATRON_254, EnsayoCBR.PATRON_508


def _cbr(c254_pct, c508_pct, rep=None):
    kw = {}
    if rep is not None:
        kw = dict(carga_254_repeticion_kN=rep[0] / 100 * P254, carga_508_repeticion_kN=rep[1] / 100 * P508)
    return EnsayoCBR(id_muestra="X", carga_254_kN=c254_pct / 100 * P254, carga_508_kN=c508_pct / 100 * P508,
                     densidad_seca=1.9, humedad_pct=10.0, **kw)


def test_254_mayor_usa_254():
    c = _cbr(12.0, 10.0)
    assert c.cbr_diseno == pytest.approx(12.0) and c.criterio_cbr == "2.54mm" and not c.resumen()["requiere_repeticion"]


def test_508_mayor_sin_repeticion_no_se_adopta():
    # Antes: max(8, 11) = 11 → subrasante «BUENA» (S3); ahora 8 → «REGULAR» (S2) y se pide repetir el ensayo
    c = _cbr(8.0, 11.0)
    assert c.cbr_diseno == pytest.approx(8.0)
    assert c.criterio_cbr == "2.54mm_requiere_repeticion" and c.resumen()["requiere_repeticion"] is True
    assert "REGULAR" in c.clasificacion_subrasante


def test_508_mayor_con_repeticion_concordante_se_adopta():
    c = _cbr(8.0, 11.0, rep=(8.5, 10.5))
    assert c.criterio_cbr == "5.08mm_confirmado_por_repeticion"
    assert c.cbr_diseno == pytest.approx(11.0)          # el del ensayo original, confirmado


def test_repeticion_que_no_confirma_usa_254():
    c = _cbr(8.0, 11.0, rep=(10.0, 9.0))
    assert c.criterio_cbr == "2.54mm_repeticion_no_confirma" and c.cbr_diseno == pytest.approx(8.0)


@pytest.mark.parametrize("kw, msg", [
    (dict(carga_254_kN=0.0), "carga_254_kN"),
    (dict(carga_508_kN=-1.0), "carga_508_kN"),
    (dict(carga_254_kN=float("nan")), "carga_254_kN"),
    (dict(carga_508_kN=True), "carga_508_kN"),
    (dict(carga_254_repeticion_kN=1.0), "las dos cargas"),
    (dict(carga_254_repeticion_kN=1.0, carga_508_repeticion_kN=float("inf")), "repeticion"),
])
def test_entradas_invalidas(kw, msg):
    base = dict(id_muestra="X", carga_254_kN=1.0, carga_508_kN=1.5, densidad_seca=1.9, humedad_pct=10.0)
    with pytest.raises(ValueError, match=msg):
        EnsayoCBR(**{**base, **kw})
