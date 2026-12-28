"""#766: el recubrimiento ingresado gobierna la posición de las barras, la separación y la masa de acero."""
import math
import re

import pytest

from src import zapata as z
from src import zapata_troncopiramidal as t
from src.viga import AREA_MM2, DIAMETRO_MM, Materiales

M = Materiales(21.0, 420.0, 420.0)
CARGAS, SUELO = z.CargasZapata(P_serv=800.0, P_u=1100.0), z.Suelo(q_adm_kpa=200.0)
L, H = 2200.0, 500.0


def _leer(texto):
    n, dia, sep = re.fullmatch(r"(\d+)#(\d+) c/(\d+) mm", texto).groups()
    return int(n), dia, int(sep)


def _prismatica(rec):
    r = z.verificar(L / 1000, L / 1000, H, 400.0, 400.0, CARGAS, SUELO, M, recubrimiento_mm=rec)
    return r.cumple, r.barras_x, r.barras_y, r.masa_acero_kg


def _tronco(rec):
    r = t.verificar(L, H, H, 400.0, CARGAS, SUELO, M, recubrimiento_mm=rec)
    return r.cumple, r.barras_x, r.barras_y, r.masa_acero_kg


@pytest.mark.parametrize("zapata", [_prismatica, _tronco])
@pytest.mark.parametrize("rec", [75.0, 100.0, 150.0])
def test_separacion_y_masa_salen_del_recubrimiento_ingresado(zapata, rec):
    cumple, bx, by, masa = zapata(rec)
    assert cumple
    a_mano = 0.0
    for texto in (bx, by):
        n, dia, sep = _leer(texto)
        db = DIAMETRO_MM[dia]
        real = (L - 2 * rec - db) / (n - 1)              # ejes extremos a rec + db/2 de cada borde
        assert sep <= real < sep + 10                    # se redondea hacia abajo
        assert max(25.0, db) + db <= real <= min(3 * H, z.SEP_MAX_ABS_MM)
        a_mano += n * AREA_MM2[dia] * (L - 2 * rec) * 7850e-9
    assert masa == pytest.approx(a_mano, rel=1e-12)


@pytest.mark.parametrize("zapata", [_prismatica, _tronco])
def test_mas_recubrimiento_da_barras_mas_cortas(zapata):
    a, b = zapata(75.0), zapata(100.0)
    if a[1].split(" ")[0] == b[1].split(" ")[0] and a[2].split(" ")[0] == b[2].split(" ")[0]:
        assert b[3] == pytest.approx(a[3] * (L - 200) / (L - 150), rel=1e-12)
    else:
        assert b[3] != a[3]


@pytest.mark.parametrize("zapata", [_prismatica, _tronco])
@pytest.mark.parametrize("rec", [74.9, 50.0, 0.0, -10.0, math.nan, math.inf, L / 2])
def test_recubrimiento_inadmisible_se_rechaza(zapata, rec):
    with pytest.raises(ValueError, match="recubrimiento"):
        zapata(rec)


def test_el_diseno_declara_su_recubrimiento():
    assert z.disenar(400, 400, CARGAS, SUELO, M, top=1)[0].recubrimiento_mm == 75.0
    assert z.disenar(400, 400, CARGAS, SUELO, M, top=1, recubrimiento_mm=100.0)[0].recubrimiento_mm == 100.0
