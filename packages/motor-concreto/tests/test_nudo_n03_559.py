"""#559 N-03 (lote 2b, Codex/Astra): γ del nudo por geometría de las vigas en las dos direcciones (C.21.7.4.1).

Valores esperados calculados a mano: Vn = γ·√f'c·Aj, φ = 0,85 (C.9.3.4(c)); √28 = 5,291502622.
Regla de C.21.7.4.1 (NSR-10, pág. C-188): una cara confina si la viga cubre al menos 3/4 de ella.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.nudo import VigasNudo, caras_confinadas, chequear_nudo, refuerzo_transversal_nudo

BASE = dict(nivel="DES", fc=28, fy=420, hc=500, bc=500, as_neg_izq=1136, as_pos_izq=852, as_neg_der=1136,
            as_pos_der=852, vcol_n=150_000)


def test_caso_codex_vigas_de_200_en_columna_de_500_no_confinan():
    """200 < 0,75·500 = 375: ninguna cara confina ⇒ γ = 1,0.
    Aj = 500·500 = 250 000 mm²; φVn = 0,85·1,0·5,291502622·250 000 = 1 124 444,31 N (antes 1 911 556 N con 'cuatro_caras')."""
    vigas = VigasNudo(200, 200, 200, 200)
    with pytest.raises(ValueError, match="contradice la geometría"):
        chequear_nudo(**BASE, bw=200, vigas=vigas, confinamiento="cuatro_caras")
    r = chequear_nudo(**BASE, bw=200, vigas=vigas)
    assert r.gamma == 1.0
    assert r.phi_vn_n == pytest.approx(1_124_444.31, abs=0.01)


def test_sin_vigas_ortogonales_el_nudo_es_no_confinado_por_defecto():
    """Sin VigasNudo no hay información ortogonal: γ = 1,0 aunque se declare 'cuatro_caras' (y la nota lo dice)."""
    r = chequear_nudo(**BASE, bw=400, confinamiento="cuatro_caras")
    assert r.gamma == 1.0
    assert r.phi_vn_n == pytest.approx(1_124_444.31, abs=0.01)
    assert "se ignoró la etiqueta 'cuatro_caras'" in r.verificaciones[0].nota


def test_dos_caras_opuestas_dan_1_2():
    """Vigas de 400 en la dirección analizada a ambos lados, ninguna ortogonal: φVn = 0,85·1,2·5,291502622·250 000
    = 1 349 333,17 N (la cifra de Codex para dos caras opuestas)."""
    r = chequear_nudo(**BASE, bw=400, vigas=VigasNudo(400, 400, None, None))
    assert r.gamma == 1.2
    assert r.phi_vn_n == pytest.approx(1_349_333.17, abs=0.01)


def test_cuatro_caras_con_vigas_suficientes_dan_1_7():
    """φVn = 0,85·1,7·5,291502622·250 000 = 1 911 555,32 N."""
    r = chequear_nudo(**BASE, bw=400, vigas=VigasNudo(400, 400, 400, 400), confinamiento="cuatro_caras")
    assert r.gamma == 1.7
    assert r.phi_vn_n == pytest.approx(1_911_555.32, abs=0.01)


@pytest.mark.parametrize("bw, confina", [(375.0, True), (374.9, False)])
def test_frontera_de_tres_cuartos(bw, confina):
    assert caras_confinadas(500, 500, VigasNudo(bw, None, None, None)).caras[0] is confina


def test_cada_direccion_se_compara_con_su_cara():
    """Columna 400 (hc, dirección analizada) × 600 (bc). Las vigas paralelas llegan a caras de ancho bc = 600 (necesitan
    ≥ 450); las ortogonales a caras de ancho hc = 400 (necesitan ≥ 300). Vigas de 350 en todo: solo confinan las dos
    ortogonales ⇒ dos caras opuestas ⇒ γ = 1,2."""
    c = caras_confinadas(400, 600, VigasNudo(350, 350, 350, 350))
    assert c.caras == (False, False, True, True)
    assert c.confinamiento == "tres_caras_o_dos_opuestas"


def test_refuerzo_reducido_exige_cuatro_caras_por_geometria():
    kw = dict(nivel="DES", h=500, b=500, n_cara=4, dia="6", estribo="3", fc=28, fyt=420, h_viga_min=600)
    with pytest.raises(ValueError, match="C.21.7.3.2"):
        refuerzo_transversal_nudo(**kw, cuatro_caras=True, vigas=VigasNudo(400, 400, 400, 300))
    assert refuerzo_transversal_nudo(**kw, cuatro_caras=True, vigas=VigasNudo(400, 400, 400, 400)).reducido


def test_bw_no_finito_se_rechaza():
    with pytest.raises(ValueError):
        VigasNudo(float("nan"))
