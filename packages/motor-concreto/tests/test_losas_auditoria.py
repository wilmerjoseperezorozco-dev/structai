"""Losas nervada, sobre vigas y colaborante, y tuberías embebidas. Validación contra algo ajeno al propio motor (R21):

- Nervio: ejemplo publicado de StructurePoint, «One-Way Wide Module (Skip Joist) Concrete Floor System Design (ACI 318-14)», 2.2.
- Tablas C.13.9: reparto de carga por igualdad de flechas de franjas cruzadas y placa apoyada de Navier (ν = 0).
- Colaborante: catálogo público NOVALOSA (Novacero, ed. 3, 2019), calculado con ANSI/SDI C-2017: 28 filas.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import losa_sobre_vigas as sv
from src import losas_comunes as lc
from src.embebidos import SolicitudEmbebidos, revisar_embebidos
from src.losa_colaborante import Lamina, SolicitudLosaColaborante, _continua, losa_colaborante, seccion_transformada
from src.losa_maciza import SolicitudLosaUnaDireccion, losa_una_direccion
from src.losa_nervada import SolicitudLosaNervada, losa_nervada

IN, FTK, KIP, PSI = 25.4, 1.3558179, 4.4482216, 0.00689476

# ── nervio ──────────────────────────────────────────────────────────────────

SP = dict(fc=5000 * PSI, fy=60000 * PSI, bw=7.33 * IN, hf=5 * IN)


@pytest.mark.parametrize("mu,d,bf,esperado", [(136.54, 18.81, 7.33, 1.774), (98.07, 18.69, 72.0, 1.173)])
def test_flexion_del_nervio_structurepoint(mu, d, bf, esperado):
    a = lc.as_requerida(mu * FTK, d * IN, bf * IN, SP["hf"], SP["bw"], SP["fc"], SP["fy"])
    assert a / IN ** 2 == pytest.approx(esperado, rel=0.005)


def test_cortante_del_nervio_structurepoint():
    """φVc = 14,54 kip sin el 10 % (ese nervio no cumple la separación) y estribos cada d/2 = 9,34 in → 9 in."""
    n = lc.Nervio(bf=72 * IN, hf=SP["hf"], bw=SP["bw"], h=21 * IN, fc=SP["fc"], fy=SP["fy"], recubrimiento=1.875 * IN)
    c = lc.cortante_nervio("x", 23.82 * KIP, 18.69 * IN, n, factor_vc=1.0)
    assert c.phi_vc_kn / KIP == pytest.approx(14.54, rel=0.03)      # 0,17·√f'c frente a 2·√f'c en psi: 2 % menos
    assert not c.cumple_sin_estribos and c.cumple and c.estribo_3_dos_ramas_cada_mm == 230


def _fibras(As, d, bf, hf, bw, fc, fy):
    """Mn integrando el bloque de Whitney por fibras, sin las fórmulas cerradas."""
    t, y, dy, c, m = As * fy, 0.0, 0.01, 0.0, 0.0
    while c < t:
        df = 0.85 * fc * (bf if y < hf else bw) * dy
        m += df * (d - y - dy / 2)
        c, y = c + df, y + dy
    return m / 1e6


def test_seccion_t_contra_fibras():
    for As, bf in ((400, 700), (1600, 300), (2200, 200)):
        assert lc.resistencia_t(As, 350, bf, 50, 150, 21, 420)[0] == pytest.approx(_fibras(As, 350, bf, 50, 150, 21, 420), rel=2e-3)


NERV = dict(luces_libres_m=[5.0, 5.0, 5.0], apoyo_extremo="viga_borde", altura_total_mm=300, loseta_superior_mm=50, ancho_nervio_mm=120,
            separacion_nervios_mm=600, aligeramiento="removible_o_liviano", aligerante_kn_m2=0.1, carga_muerta_adicional_kn_m2=2.5,
            carga_viva_kn_m2=1.8, fc_mpa=21, fy_mpa=420)


def test_nervada_a_mano():
    v = losa_nervada(SolicitudLosaNervada(**NERV)).valor
    pp = 23.52 * (0.05 + 0.25 * 0.12 / 0.6) + 0.1
    wu = 1.2 * (pp + 2.5) + 1.6 * 1.8
    assert v.factible, v.motivos_no_factible
    assert v.peso_propio_kn_m2 == pytest.approx(pp) and v.wu_nervio_kn_m == pytest.approx(0.6 * wu)
    assert v.altura_minima_tabla_mm == pytest.approx(5300 / 18.5)
    m = {f.ubicacion: f for f in v.flexion}
    assert m["apoyo 2 (interior), negativo"].mu_kn_m == pytest.approx(0.6 * wu * 25 / 10)
    assert all(f.phi_mn_kn_m >= f.mu_kn_m for f in v.flexion)
    assert v.riostras.separacion_libre_maxima_mm == 3000 and v.riostras.cantidad_por_vano == [1, 1, 1]
    assert v.conducto_maximo_en_loseta_mm == 25


@pytest.mark.parametrize("cambio,texto", [
    ({"separacion_nervios_mm": 900}, "C.8.13.3"), ({"ancho_nervio_mm": 80}, "C.8.13.2"), ({"loseta_superior_mm": 40}, "C.21.11.6"),
    ({"altura_total_mm": 250}, "Deflexión"), ({"soporta_particiones_fragiles": True}, "frágiles"),
    ({"altura_total_mm": 290, "luces_libres_m": [6.0, 6.0]}, "Deflexión")])
def test_nervada_no_factible_dice_por_que(cambio, texto):
    v = losa_nervada(SolicitudLosaNervada(**{**NERV, **cambio})).valor
    assert not v.factible and any(texto in m for m in v.motivos_no_factible)


@pytest.mark.parametrize("cambio", [{"luces_libres_m": [5, 7]}, {"luces_libres_m": [5.0]}, {"voladizo_m": 2.5}, {"carga_viva_kn_m2": 20}])
def test_nervada_fuera_de_dominio(cambio):
    with pytest.raises(ValueError):
        losa_nervada(SolicitudLosaNervada(**{**NERV, **cambio}))


def test_nervada_aleatorias_resisten_lo_que_piden():
    rnd, k = random.Random(4), 0
    for _ in range(200):
        s = SolicitudLosaNervada(**{**NERV, "luces_libres_m": [rnd.uniform(3, 7)] * rnd.randint(2, 4), "altura_total_mm": rnd.randint(200, 500),
                                    "ancho_nervio_mm": rnd.choice([100, 120, 150]), "carga_viva_kn_m2": rnd.choice([1.8, 2, 5])})
        v = losa_nervada(s).valor
        if v.factible:
            k += 1
            assert all(f.phi_mn_kn_m >= f.mu_kn_m and f.as_provista_mm2 >= f.as_minima_mm2 for f in v.flexion)
            assert all(c.vu_kn <= c.phi_vc_kn or c.estribo_3_dos_ramas_cada_mm for c in v.cortante)
    assert k > 40


# ── voladizo en la maciza ───────────────────────────────────────────────────

MAC = dict(luces_libres_m=[4.0, 4.0], apoyo_extremo="viga_borde", carga_muerta_adicional_kn_m2=1.5, carga_viva_kn_m2=1.8, fc_mpa=21, fy_mpa=420)


def test_maciza_con_voladizo():
    v = losa_una_direccion(SolicitudLosaUnaDireccion(**MAC, voladizo_m=1.5)).valor
    sec = next(x for x in v.secciones if x.ubicacion.startswith("voladizo"))
    assert sec.mu_kn_m_por_m == pytest.approx(v.wu_kn_m2 * 1.5 ** 2 / 2) and sec.phi_mn_kn_m_por_m >= sec.mu_kn_m_por_m
    assert next(c for c in v.cortantes if c.ubicacion.startswith("voladizo")).vu_kn_por_m == pytest.approx(v.wu_kn_m2 * 1.5)
    # ℓ/10 gobierna sobre 4,3/24 = 179 mm si el voladizo pasa de 1,79 m; aquí no se permite más de 0,4 del vano
    assert losa_una_direccion(SolicitudLosaUnaDireccion(**MAC, voladizo_m=1.8)).valor.metodo == "no aplica"


def test_maciza_sin_voladizo_no_cambia():
    a = losa_una_direccion(SolicitudLosaUnaDireccion(**MAC)).model_dump()
    assert a == losa_una_direccion(SolicitudLosaUnaDireccion(**MAC, voladizo_m=0)).model_dump()


# ── tablas C.13.9 ───────────────────────────────────────────────────────────

def test_reparto_de_carga_sale_de_igualar_flechas():
    """k = 5, 2, 1 (apoyada, un borde continuo, dos): wa = kb/(kb + ka·m⁴)."""
    k = {0: 5, 1: 2, 2: 1}
    for (na, nb), caso in sv.CASOS.items():
        for m in sv.M_TABLA:
            esperado = k[nb] / (k[nb] + k[na] * m ** 4)
            assert sv.coeficiente(sv.QA, m, caso) == pytest.approx(esperado, abs=0.0125), (caso, m)


def _navier(m):
    """Momentos en el centro de una placa apoyada, ν = 0, en w·a² y w·b²; a = m, b = 1."""
    ma = mb = 0.0
    for i in range(1, 60, 2):
        for j in range(1, 60, 2):
            c = 16 / math.pi ** 4 * math.sin(i * math.pi / 2) * math.sin(j * math.pi / 2) / (i * j * ((i / m) ** 2 + j ** 2) ** 2)
            ma, mb = ma + c * (i / m) ** 2, mb + c * j ** 2
    return ma / m ** 2, mb


def test_caso_1_contra_la_placa_elastica():
    for m in sv.M_TABLA:
        a, b = _navier(m)
        assert sv.coeficiente(sv.CA_L, m, 1) == pytest.approx(a, abs=0.0015)
        assert sv.coeficiente(sv.CB_L, m, 1) == pytest.approx(b, abs=0.002)


def test_tablas_coherentes():
    """Simetría a ↔ b en m = 1, ceros donde no hay continuidad y monotonía: detecta un dígito mal copiado."""
    par = {1: 1, 2: 2, 3: 5, 5: 3, 4: 4, 6: 7, 7: 6, 8: 9, 9: 8}
    for ta, tb in ((sv.CA_NEG, sv.CB_NEG), (sv.CA_D, sv.CB_D), (sv.CA_L, sv.CB_L)):
        for i, j in par.items():
            assert abs(ta[1.0][i - 1] - tb[1.0][j - 1]) <= 0.001 + 1e-12     # la norma trae 0,075 y 0,076 en los casos 5 y 3
    for (na, nb), caso in sv.CASOS.items():
        assert (sv.CA_NEG[1.0][caso - 1] == 0) == (na == 0) and (sv.CB_NEG[1.0][caso - 1] == 0) == (nb == 0)
        for t, signo in ((sv.CA_NEG, 1), (sv.CA_D, 1), (sv.CA_L, 1), (sv.QA, 1), (sv.CB_NEG, -1), (sv.CB_D, -1), (sv.CB_L, -1)):
            col = [t[m][caso - 1] for m in sv.M_TABLA]
            assert all(signo * (b - a) >= 0 for a, b in zip(col, col[1:])), (caso, col)
            seg = [b - 2 * a + c for c, a, b in zip(col, col[1:], col[2:])]
            assert max(map(abs, seg)) <= (0.0201 if t is sv.QA else 0.0045), (caso, col)


SV = dict(luz_corta_m=5.0, luz_larga_m=6.0, bordes_continuos_luz_corta=1, bordes_continuos_luz_larga=1,
          seccion={"tipo": "maciza", "espesor_mm": 150}, viga_ancho_mm=300, viga_altura_mm=500, carga_muerta_adicional_kn_m2=2.0,
          carga_viva_kn_m2=1.8, fc_mpa=21, fy_mpa=420)
RET = {"tipo": "reticular", "altura_total_mm": 300, "loseta_superior_mm": 50, "ancho_nervio_mm": 120, "separacion_nervios_mm": 800,
       "aligeramiento": "removible_o_liviano", "aligerante_kn_m2": 0.0}


def test_sobre_vigas_maciza_a_mano():
    v = sv.losa_sobre_vigas(sv.SolicitudLosaSobreVigas(**SV)).valor
    d = 23.52 * 0.15 + 2.0
    m = 5 / 6
    f = (m - 0.80) / 0.05
    ca = 0.071 * (1 - f) + 0.066 * f
    dem = {x.nombre: x.demanda for x in v.momentos_kn_m_por_m}
    assert v.caso_tabla == 4 and v.factible, v.motivos_no_factible
    assert dem["Momento, luz corta, negativo en borde continuo"] == pytest.approx(ca * (1.2 * d + 1.6 * 1.8) * 25)
    assert dem["Momento, luz corta, negativo en borde discontinuo"] == pytest.approx(dem["Momento, luz corta, positivo"] / 3)
    assert all(x.cumple for x in v.momentos_kn_m_por_m)
    alfa = 300 * 500 ** 3 / (150 ** 3 * 6300)                   # 1,76 < 2: rige C.9-12; el método vale porque 500 ≥ 3·150
    assert v.alfa_f_minimo == pytest.approx(alfa)
    assert v.espesor_minimo_mm == pytest.approx(6000 * 1.1 / (36 + 5 * 1.2 * (alfa - 0.2)))


def test_la_carga_a_las_vigas_cierra_con_la_del_panel():
    s = sv.SolicitudLosaSobreVigas(**SV)
    v = sv.losa_sobre_vigas(s).valor
    larga, corta = (c.carga_mayorada_kn_m for c in v.cargas_vigas)
    total = 2 * larga * 6 + 2 * corta * 5
    assert total >= v.wu_kn_m2 * 30 - 1e-6                     # el mínimo de C.13.9.10.1 solo puede sumar
    assert larga == pytest.approx(v.fraccion_luz_corta * v.wu_kn_m2 * 2.5)


def test_reticular_sobre_vigas():
    r = sv.losa_sobre_vigas(sv.SolicitudLosaSobreVigas(**{**SV, "seccion": RET, "viga_ancho_mm": 400, "viga_altura_mm": 600}))
    v = r.valor
    assert not v.refuerzo_macizo and v.refuerzo_nervios and v.loseta
    assert any("loseta" in m.lower() for m in v.motivos_no_factible)        # 680 mm libres/12 = 57 mm > 50
    bien = {**RET, "loseta_superior_mm": 60, "separacion_nervios_mm": 700}
    v2 = sv.losa_sobre_vigas(sv.SolicitudLosaSobreVigas(**{**SV, "seccion": bien, "viga_ancho_mm": 500, "viga_altura_mm": 650})).valor
    assert v2.factible, v2.motivos_no_factible
    assert v2.peso_propio_kn_m2 == pytest.approx(23.52 * (0.06 + 0.24 * 0.12 * 1.28 / 0.49))
    assert any("losa-columna" in a for a in r.advertencias)


def test_sobre_vigas_limites():
    assert not sv.losa_sobre_vigas(sv.SolicitudLosaSobreVigas(**{**SV, "viga_altura_mm": 200})).valor.factible
    for malo in ({"luz_corta_m": 7}, {"luz_corta_m": 2.5}):
        with pytest.raises(ValueError):
            sv.losa_sobre_vigas(sv.SolicitudLosaSobreVigas(**{**SV, **malo}))


# ── colaborante ─────────────────────────────────────────────────────────────

HC = (50, 60, 80, 100, 120, 140, 160)
NOVA = {   # altura, espesor: Fy, As, I, S+, S−, peso, concreto en valles (m³/m²), φMn (t·m/m), I promedio (cm⁴/m), luces sin puntal
    (55, 0.76): (255, 903, 368900, 11460, 12810, 7.47, .0249, (.950, 1.109, 1.442, 1.789, 2.145, 2.508, 2.875),
                 (593.57, 773.98, 1238.75, 1861.98, 2667.20, 3677.76, 4916.88), (1.853, 2.230, 2.257)),
    (55, 1.00): (255, 1202, 523800, 16760, 18840, 9.82, .0247, (1.230, 1.437, 1.872, 2.327, 2.796, 3.274, 3.759),
                 (654.57, 851.84, 1358.74, 2035.55, 2906.07, 3993.85, 5322.30), (2.078, 2.785, 2.567)),
    (76, 0.76): (340, 983, 814700, 20420, 22380, 8.13, .0333, (1.541, 1.761, 2.226, 2.715, 3.221, 3.739, 4.266),
                 (949.0, 1185.03, 1769.53, 2524.21, 3472.91, 4639.17, 6046.33), (2.298, 2.973, 2.838)),
    (76, 1.00): (255, 1310, 1146400, 29590, 31110, 10.70, .0332, (1.494, 1.704, 2.150, 2.622, 3.112, 3.616, 4.130),
                 (1047.78, 1304.6, 1939.96, 2758.08, 3783.0, 5038.46, 6547.99), (2.604, 3.472, 3.216))}
# El catálogo no da el centroide: se despeja de la PRIMERA fila de cada lámina y las otras 24 son predicción
YB = {(55, 0.76): 28.4, (55, 1.0): 28.5, (76, 0.76): 39.3, (76, 1.0): 39.7}


def _lamina(k, **c):
    fy, As, i, sp, sn, peso, valles, *_ = NOVA[k]
    return Lamina(**{**dict(altura_mm=k[0], paso_mm=200, ancho_medio_valle_mm=200 * valles * 1000 / k[0], espesor_base_mm=k[1], fy_mpa=fy,
                            peso_kn_m2=peso * 9.80665e-3, as_mm2_m=As, centroide_mm=YB[k], inercia_mm4_m=i, s_positivo_mm3_m=sp,
                            s_negativo_mm3_m=sn, area_almas_mm2_m=0.35 * As, area_aleta_inferior_mm2_m=0.3 * As, fuente="Novacero 2019"), **c})


@pytest.mark.parametrize("k", list(NOVA))
def test_compuesta_contra_el_catalogo(k):
    for hc, mn, inercia in zip(HC, NOVA[k][7], NOVA[k][8]):
        sc, ic, iu = seccion_transformada(_lamina(k), hc, 21.0)
        assert 0.85 * sc * NOVA[k][0] / 9.80665e6 == pytest.approx(mn, rel=0.012)
        assert (ic + iu) / 2e4 == pytest.approx(inercia, rel=0.05)
        assert (ic + iu) / 2e4 <= inercia                       # del lado seguro: flecha mayor que la del catálogo


COL = dict(luz_m=1.8, vanos_formaleta=3, apuntalada=False, concreto_sobre_cresta_mm=60, fc_mpa=21, pernos_19mm_por_m=0,
           carga_muerta_adicional_kn_m2=1.5, carga_viva_kn_m2=1.8)


def test_luz_sin_apuntalar_no_supera_la_del_catalogo_en_mas_de_17_por_ciento():
    """Sin el 50 % de concreto fresco en 2 y 3 vanos la diferencia llegaba a +33 %. Con él queda entre −14 y +16 %; el resto es
    arrugamiento del alma, que aquí no se calcula: por eso se puede declarar la luz del catálogo y rige la menor."""
    for k, fila in NOVA.items():
        for n in (1, 2, 3):
            v = losa_colaborante(SolicitudLosaColaborante(**{**COL, "lamina": _lamina(k), "vanos_formaleta": n,
                                                             "concreto_sobre_cresta_mm": 50})).valor
            assert 0.85 <= v.luz_maxima_sin_apuntalar_m / fila[9][n - 1] <= 1.17, (k, n, v.luz_maxima_sin_apuntalar_m, fila[9][n - 1])


def test_rige_la_luz_del_catalogo_si_es_menor():
    s = {**COL, "lamina": _lamina((55, 0.76)), "luz_m": 1.85}
    assert losa_colaborante(SolicitudLosaColaborante(**s)).valor.apuntalamiento == "no_requerido"
    v = losa_colaborante(SolicitudLosaColaborante(**s, luz_sin_apuntalar_catalogo_m=1.7)).valor
    assert v.luz_maxima_sin_apuntalar_m == 1.7 and v.apuntalamiento == "requerido" and not v.factible


def test_viga_continua_con_valores_conocidos():
    assert _continua(1, 2, 3, 0)[0] == pytest.approx(3 * 4 / 8)
    p, q = _continua(2, 1, 1, 0)
    assert (p, q) == pytest.approx((9 / 128, 1 / 8))
    p, q = _continua(3, 1, 1, 0)
    assert (p, q) == pytest.approx((0.08, 0.10))
    p, q = _continua(3, 1, 1e-9, 1)
    assert (p, q) == pytest.approx((0.1013, 0.1167), abs=2e-4)


def test_colaborante_pernos_y_puntales():
    f = lambda **c: losa_colaborante(SolicitudLosaColaborante(**{**COL, "lamina": _lamina((55, 0.76)), **c})).valor  # noqa: E731
    a = f()
    assert a.factible, a.motivos_no_factible
    medio, todo = f(pernos_19mm_por_m=a.pernos_requeridos_por_m / 2), f(pernos_19mm_por_m=a.pernos_requeridos_por_m)
    assert a.phi_mn_kn_m_por_m < medio.phi_mn_kn_m_por_m < todo.phi_mn_kn_m_por_m == pytest.approx(a.phi_mn_con_pernos_kn_m_por_m)
    # con pernos, a mano: 0,85·As·Fy·(d − a/2)
    d, blk = 115 - 28.4, 903 * 255 / (0.85 * 21 * 1000)
    assert a.phi_mn_con_pernos_kn_m_por_m == pytest.approx(0.85 * 903 * 255 * (d - blk / 2) / 1e6)
    larga = f(luz_m=3.2)
    assert larga.apuntalamiento == "requerido" and not larga.factible
    assert f(luz_m=3.2, apuntalada=True).apuntalamiento == "declarado"
    assert a.as_retraccion_mm2_m == 59.3 and f(concreto_sobre_cresta_mm=100).as_retraccion_mm2_m == pytest.approx(75)
    assert not f(concreto_sobre_cresta_mm=45).factible


def test_la_viva_admisible_agota_la_losa():
    s = {**COL, "lamina": _lamina((55, 0.76))}
    v = losa_colaborante(SolicitudLosaColaborante(**s)).valor
    q = v.carga_sobreimpuesta_admisible_kn_m2
    justo = losa_colaborante(SolicitudLosaColaborante(**{**s, "carga_viva_kn_m2": q * 0.999})).valor
    pasa = losa_colaborante(SolicitudLosaColaborante(**{**s, "carga_viva_kn_m2": q * 1.01})).valor
    assert not pasa.factible
    assert all(c.cumple for c in justo.compuesta if "Interacción" not in c.nombre)


def test_lamina_gruesa_no_suma_resistencia_y_entradas_imposibles():
    g = losa_colaborante(SolicitudLosaColaborante(**{**COL, "lamina": _lamina((55, 1.0), espesor_base_mm=1.52, as_mm2_m=1700)})).valor
    b = losa_colaborante(SolicitudLosaColaborante(**{**COL, "lamina": _lamina((55, 1.0), espesor_base_mm=1.20, as_mm2_m=1700)})).valor
    assert g.phi_mn_kn_m_por_m < b.phi_mn_kn_m_por_m
    with pytest.raises(ValidationError):
        _lamina((55, 0.76), espesor_base_mm=0.5)
    with pytest.raises(ValueError):
        losa_colaborante(SolicitudLosaColaborante(**{**COL, "lamina": _lamina((55, 0.76), centroide_mm=60)}))


# ── tuberías ────────────────────────────────────────────────────────────────

def _emb(elemento, D, sep=1000, uso="electrica", n=1, mat="pvc"):
    return revisar_embebidos(SolicitudEmbebidos(elemento=elemento, tuberias=[
        {"uso": uso, "diametro_exterior_mm": D, "separacion_ejes_mm": sep, "material": mat, "cantidad": n}]))


def test_conduit_en_loseta_de_50():
    e = {"tipo": "losa_nervada", "expuesto": False, "altura_total_mm": 300, "loseta_superior_mm": 50}
    assert _emb(e, 21.3).valor.cumple                          # 1/2"
    v = _emb(e, 26.7).valor                                    # 3/4"
    assert not v.cumple and v.diametro_maximo_mm == 25
    assert _emb({**e, "loseta_superior_mm": 52}, 26.7).valor.cumple
    assert not _emb({**e, "expuesto": True}, 21.3).valor.cumple


def test_sanitaria_de_4_pulgadas_no_cabe_en_losas_corrientes():
    for t in (120, 150, 200, 300):
        assert not _emb({"tipo": "losa_maciza", "expuesto": False, "espesor_mm": t}, 114, uso="sanitaria").valor.cumple
    assert _emb({"tipo": "losa_maciza", "expuesto": False, "espesor_mm": 345}, 114, uso="sanitaria").valor.cumple


def test_columna_cuatro_por_ciento():
    c = {"tipo": "columna", "expuesto": False, "lado_1_mm": 300, "lado_2_mm": 300}
    assert _emb(c, 60).valor.cumple and not _emb(c, 73).valor.cumple      # 3,1 % y 4,65 %
    assert not _emb(c, 60, n=2).valor.cumple
    assert _emb(c, 60).valor.diametro_maximo_mm == pytest.approx(math.sqrt(4 * 0.04 * 90000 / math.pi))


def test_separacion_y_material():
    e = {"tipo": "losa_maciza", "expuesto": False, "espesor_mm": 120}
    v = _emb(e, 26.7, sep=60).valor
    assert not v.cumple and "80 mm" in v.tuberias[0].recomendacion
    assert any("Aluminio" in a for a in _emb(e, 26.7, mat="aluminio").advertencias)


def test_diametro_maximo_es_el_limite_real():
    for e in ({"tipo": "losa_maciza", "espesor_mm": 100}, {"tipo": "muro", "espesor_mm": 200}, {"tipo": "viga", "ancho_mm": 300, "altura_mm": 400},
              {"tipo": "losa_colaborante", "concreto_sobre_cresta_mm": 70}, {"tipo": "losa_nervada", "altura_total_mm": 250, "loseta_superior_mm": 60},
              {"tipo": "columna", "lado_1_mm": 400, "lado_2_mm": 500}):
        for exp in (True, False):
            x = {**e, "expuesto": exp}
            D = _emb(x, 1).valor.diametro_maximo_mm
            if D > 1:
                assert _emb(x, D - 0.01).valor.cumple and not _emb(x, D + 0.01).valor.cumple, x
