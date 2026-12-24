"""Anclaje de los tensores (NSR-10 C-A.4.3) contra cálculo a mano.

Longitudes de desarrollo, f'c = 28 MPa (√f'c = 5,2915), fy = 420 MPa, λ = 1:
- recta No. 8 (db = 25,4 > 20 mm), «otros casos» de C.12.2.2: ℓd = 420·25,4/(1,1·5,2915) = 1 832,8 mm
- recta db = 16 «favorable»: ℓd = 420·16/(2,1·5,2915) = 604,7 mm; con As req/As sum = 0,3 → 181,4 → mínimo 300 mm
- gancho db = 25,4: ℓdh = 0,24·420·25,4/5,2915 = 483,85 mm; × 0,7 (C.12.5.3 a) = 338,70 mm
- f'c = 100 MPa: √f'c se limita a 8,3 MPa (C.12.1.2): ℓd = 420·25,4/(1,1·8,3) = 1 168,5 mm
- ψt·ψe = 1,3·1,5 = 1,95 se limita a 1,7 (C.12.2.4)

Viga alta del caso de test_puntal_tensor (T = 750 kN, As req = 750 000/(0,75·420) = 2 381,0 mm²) con 6 No. 8 = 3 060 mm²:
As req/As sum = 0,77809. Longitud disponible en el apoyo con el supuesto declarado: ℓb + (wt/2)/tanθ + voladizo −
recubrimiento = 300 + 100/(1/1,5) + 150 − 50 = 550 mm.
- gancho con C.12.5.3(a): ℓdh = 338,70·0,77809 = 263,5 mm ≤ 550 → cumple
- recta: ℓd = 1 832,8·0,77809 = 1 426,1 mm > 550 → no cumple
"""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.puntal_tensor import (AnclajeTensor, ModeloPuntalTensor, longitud_desarrollo_mm,  # noqa: E402
                               longitud_disponible_nodo_apoyo, verificar, viga_alta_carga_concentrada)

TH = math.degrees(math.atan2(1.0, 1.5))


def _a(tipo="recto", db=25.4, **kw):
    return AnclajeTensor("A", "B", "A", tipo, db, kw.pop("disp", 550.0), **kw)


def test_recta_barra_grande_otros_casos():
    ld, nota = longitud_desarrollo_mm(_a(), 420, 28, 1.0)
    assert ld == pytest.approx(1832.8, abs=0.1) and "C.12.2.2" in nota


def test_recta_barra_pequena_favorable_y_minimo_300():
    assert longitud_desarrollo_mm(_a(db=16, condicion_c12_2_2="favorable"), 420, 28, 1.0)[0] == pytest.approx(604.7, abs=0.1)
    assert longitud_desarrollo_mm(_a(db=16, condicion_c12_2_2="favorable"), 420, 28, 1.0, 0.3)[0] == 300.0


def test_gancho_factor_07_y_minimo_8db():
    a = _a("gancho", gancho_recubrimiento_c12_5_3a=True)
    assert longitud_desarrollo_mm(a, 420, 28, 1.0)[0] == pytest.approx(338.70, abs=0.01)
    assert longitud_desarrollo_mm(a, 420, 28, 1.0, 0.5)[0] == pytest.approx(8 * 25.4)   # 169,4 < 8db = 203,2


def test_raiz_fc_limitada_y_producto_psi():
    assert longitud_desarrollo_mm(_a(), 420, 100, 1.0)[0] == pytest.approx(1168.5, abs=0.1)
    ld17 = longitud_desarrollo_mm(_a(psi_t=1.3, psi_e=1.5), 420, 28, 1.0)[0]
    assert ld17 == pytest.approx(1832.8 * 1.7, abs=0.2)


def test_gancho_epoxico_y_mecanico_no_se_calculan():
    assert isinstance(longitud_desarrollo_mm(_a("gancho", psi_e=1.2), 420, 28, 1.0), str)
    assert isinstance(longitud_desarrollo_mm(_a("mecanico"), 420, 28, 1.0), str)


def test_longitud_disponible_supuesto_declarado():
    assert longitud_disponible_nodo_apoyo(300, 200, TH, 150, 50) == pytest.approx(550.0)
    with pytest.raises(ValueError):
        longitud_disponible_nodo_apoyo(300, 200, 90, 150, 50)


def _viga(*anclajes):
    p = viga_alta_carga_concentrada(luz_m=3.0, h_mm=1200, b_mm=400, pu_kn=1000, ancho_apoyo_mm=300, ancho_placa_mm=300,
                                    ancho_tensor_mm=200, fc_mpa=28, area_tensor_mm2=3060)
    m = p.modelo
    return ModeloPuntalTensor(m.nodos, m.barras, m.cargas, m.apoyos, m.espesor_mm, m.fc_mpa, m.fy_mpa, m.lambda_concreto,
                              m.anchos_carga_mm, tuple(anclajes))


def test_viga_alta_gancho_cumple_y_recta_no():
    disp = longitud_disponible_nodo_apoyo(300, 200, TH, 150, 50)
    r = verificar(_viga(AnclajeTensor("A", "B", "A", "gancho", 25.4, disp, gancho_recubrimiento_c12_5_3a=True),
                        AnclajeTensor("A", "B", "B", "recto", 25.4, disp)))
    va = [v for v in r.verificaciones if v.nombre == "Anclaje del tensor A-B en el nodo A"][0]
    vb = [v for v in r.verificaciones if v.nombre == "Anclaje del tensor A-B en el nodo B"][0]
    assert va.demanda == pytest.approx(263.5, abs=0.1) and va.cumple and "C-A.4.3.2" in va.norma
    assert vb.demanda == pytest.approx(1426.1, abs=0.1) and not vb.cumple
    assert not r.cumple_lo_verificado
    assert not any("Anclaje del tensor A-B" in p and "NO VERIFICADO" in p for p in r.pendientes)
    assert any("C.7.1" in p for p in r.pendientes)


def test_sin_anclaje_declarado_queda_pendiente_por_extremo():
    r = verificar(_viga())
    pend = [p for p in r.pendientes if p.startswith("Anclaje del tensor A-B")]
    assert len(pend) == 2 and all("NO VERIFICADO" in p for p in pend)
    assert not _anclajes(r)


def _anclajes(r):
    return [v for v in r.verificaciones if v.nombre.startswith("Anclaje")]


def test_anclaje_que_no_es_extremo_de_tensor_falla():
    with pytest.raises(ValueError):
        _viga(AnclajeTensor("A", "C", "A", "recto", 25.4, 500))
    with pytest.raises(ValueError):
        _viga(AnclajeTensor("A", "B", "A", "recto", 25.4, 500), AnclajeTensor("B", "A", "A", "recto", 25.4, 500))
