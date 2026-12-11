"""Lote D de la auditoría #933: booleanos y no finitos en contratos y núcleos de motor-concreto (#714, #760–#762, #764).

Cada caso fue rojo en master 5070ba6: `true` entraba como 1, y NaN daba «riesgo bajo» (#760), `cumple=True` en el
anclaje (#762) o en el muro (#764). Ahora todos fallan con un error explícito y los casos válidos no cambian.
"""
import math

import pytest
from pydantic import ValidationError

from src.columna_biaxial import SolicitudColumnaBiaxial
from src.contrato_api import SolicitudTalud, SolicitudZapata
from src.contrato_elementos import SolicitudColumnaConcreto, SolicitudVigaConcreto
from src.movimientos_vecinos import (asentamiento, distorsion_columnas, efecto_vecino, pendiente_maxima,
                                     tamizado_rankin, umbrales_wahls)
from src.muro_contencion import GeometriaMuro, Relleno, SueloApoyo, verificar_estabilidad, verificar_estabilidad_sismica
from src.pantalla_multinivel import anclaje
from src.tablestaca import CasoPantalla, Estrato, dimensionar_un_apoyo, dimensionar_voladizo, seccion_acero

MALOS = [math.nan, math.inf, -math.inf, True, False]
IDS = ["nan", "+inf", "-inf", "true", "false"]

# ── #714: contratos Pydantic ────────────────────────────────────────────────────────────────────────────────────────
MAT = dict(fc_mpa=21.0, fy_mpa=420.0, fyt_mpa=420.0)
DEMANDA = dict(luz_libre_m=5.6, m_neg_apoyo_kn_m=120, m_pos_apoyo_kn_m=0, m_pos_vano_kn_m=90, v_max_kn=110,
               v_gravedad_kn=110, w_gravedad_kn_m=36, v_centro_kn=80)
VIGA = dict(b_mm=300, h_mm=500, nivel="DMI", materiales=MAT, recubrimiento_mm=40, demanda=DEMANDA)
COMB = [dict(pu_kn=900, m_gravedad_sup_kn_m=40, m_gravedad_inf_kn_m=-30, con_sismo=False)]
COLUMNA = dict(h_mm=450, b_mm=450, nivel="DMI", materiales=MAT, recubrimiento_mm=40, combinaciones=COMB, v_max_kn=80,
               v_sismo_kn=60, delta_s=1.0, k=1.0, luz_libre_m=2.6, beta_dns=0.7)
BIAXIAL = dict(b_mm=500, h_mm=500, barras_cara_b=3, barras_cara_h=3, barra="7", estribo="3", recubrimiento_mm=40,
               fc_mpa=28, fy_mpa=420, combinaciones=[dict(pu_kn=1000, mux_kn_m=100, muy_kn_m=100)])
ZAPATA = dict(c1_mm=400, c2_mm=400, P_serv=800.0, P_u=1100.0, q_adm_kpa=200.0, profundidad_desplante_m=1.5,
              peso_unitario_relleno_kn_m3=17.0, asentamiento_max_mm=25.0, ks_kn_m3=None, fc_mpa=21.0, fy_mpa=420.0)
TALUD = dict(altura_m=5.0, angulo_deg=45.0, gamma_kn_m3=18.0, c_kpa=15.0, phi_deg=28.0, prof_freatico_m=None,
             sobrecarga_kpa=0.0, kh=0.0, estado="diseno")


def _con(base: dict, ruta: tuple, v):
    d = {k: (dict(x) if isinstance(x, dict) else [dict(e) for e in x] if isinstance(x, list) else x) for k, x in base.items()}
    obj = d
    for k in ruta[:-1]:
        obj = obj[k]
    obj[ruta[-1]] = v
    return d


CASOS_CONTRATO = [
    (SolicitudVigaConcreto, VIGA, ("b_mm",)), (SolicitudVigaConcreto, VIGA, ("demanda", "v_max_kn")),
    (SolicitudVigaConcreto, VIGA, ("materiales", "fc_mpa")),
    (SolicitudColumnaConcreto, COLUMNA, ("h_mm",)), (SolicitudColumnaConcreto, COLUMNA, ("combinaciones", 0, "pu_kn")),
    (SolicitudColumnaConcreto, COLUMNA, ("beta_dns",)),
    (SolicitudColumnaBiaxial, BIAXIAL, ("barras_cara_b",)), (SolicitudColumnaBiaxial, BIAXIAL, ("fc_mpa",)),
    (SolicitudColumnaBiaxial, BIAXIAL, ("combinaciones", 0, "mux_kn_m")),
    (SolicitudZapata, ZAPATA, ("P_serv",)), (SolicitudZapata, ZAPATA, ("Mx_u",)), (SolicitudZapata, ZAPATA, ("ks_kn_m3",)),
    (SolicitudTalud, TALUD, ("c_kpa",)), (SolicitudTalud, TALUD, ("kh",)), (SolicitudTalud, TALUD, ("prof_freatico_m",)),
]


@pytest.mark.parametrize("modelo, base, ruta", CASOS_CONTRATO, ids=[f"{m.__name__}.{'.'.join(map(str, r))}" for m, _, r in CASOS_CONTRATO])
@pytest.mark.parametrize("v", MALOS, ids=IDS)
def test_contratos_rechazan_booleanos_y_no_finitos(modelo, base, ruta, v):
    with pytest.raises(ValidationError):
        modelo(**_con(base, ruta, v))


@pytest.mark.parametrize("modelo, base", [(SolicitudVigaConcreto, VIGA), (SolicitudColumnaConcreto, COLUMNA),
                                          (SolicitudColumnaBiaxial, BIAXIAL), (SolicitudZapata, ZAPATA),
                                          (SolicitudTalud, TALUD)])
def test_contratos_siguen_aceptando_enteros_y_flotantes(modelo, base):
    modelo(**base)


# ── #760: movimientos de vecinos ────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("v", MALOS, ids=IDS)
def test_tamizado_rankin_no_da_riesgo_bajo_con_entrada_invalida(v):
    with pytest.raises(ValueError):
        tamizado_rankin(v, 0.0)
    with pytest.raises(ValueError):
        tamizado_rankin(0.0, v)


@pytest.mark.parametrize("v", MALOS, ids=IDS)
def test_vecinos_rechazan_entradas_invalidas(v):
    for llamada in (lambda: asentamiento(1.0, v, "arena"), lambda: asentamiento(v, 6.0, "arena"),
                    lambda: asentamiento([1.0, v], 6.0, "arena"), lambda: asentamiento(1.0, 6.0, "arena", v),
                    lambda: pendiente_maxima(6.0, "arena", v, 10.0), lambda: umbrales_wahls(v),
                    lambda: efecto_vecino(6.0, "arena", 1.0, v), lambda: efecto_vecino(6.0, "arena", 1.0, 5.0, fs_fondo=v,
                                                                                       fs_fondo_requerido=1.5),
                    lambda: distorsion_columnas(6.0, "arena", [1.0, v])):
        with pytest.raises(ValueError):
            llamada()


def test_vecinos_validos_conservan_su_clasificacion():
    assert tamizado_rankin(0.0, 0.0).categoria == 1
    e = efecto_vecino(6.0, "arena", 1.0, 5.0, fs_fondo=2.0, fs_fondo_requerido=1.5)
    assert all(math.isfinite(x) for x in (e.asentamiento_maximo_m, e.pendiente_maxima, e.asentamiento_diferencial_m))


# ── #761: tablestacas ───────────────────────────────────────────────────────────────────────────────────────────────
CASO = CasoPantalla((Estrato(30.0, 18.0, 0.0, 30.0, 20.0),), 4.0)


@pytest.mark.parametrize("v", MALOS, ids=IDS)
def test_tablestacas_rechazan_escalares_invalidos(v):
    for llamada in (lambda: dimensionar_voladizo(CASO, v, factorizar="kp", factor_longitud=1.2),
                    lambda: dimensionar_voladizo(CASO, 1.5, factorizar="kp", factor_longitud=v),
                    lambda: dimensionar_voladizo(CASO, 1.5, factorizar="kp", factor_longitud=1.2, empotramiento_min_m=v),
                    lambda: dimensionar_un_apoyo(CASO, v, 1.5, factorizar="kp", factor_longitud=1.2),
                    lambda: dimensionar_un_apoyo(CASO, 1.0, v, factorizar="kp", factor_longitud=1.2),
                    lambda: dimensionar_un_apoyo(CASO, 1.0, 1.5, factorizar="kp", factor_longitud=v)):
        with pytest.raises(ValueError):
            llamada()
    r = dimensionar_voladizo(CASO, 1.5, factorizar="kp", factor_longitud=1.2)
    with pytest.raises(ValueError):
        seccion_acero(r, v)


def test_tablestaca_valida_sigue_finita():
    r = dimensionar_voladizo(CASO, 1.5, factorizar="kp", factor_longitud=1.2)
    assert math.isfinite(r.longitud_total_m) and math.isfinite(seccion_acero(r, 250.0).modulo_requerido_cm3_por_m)


# ── #762: anclaje ───────────────────────────────────────────────────────────────────────────────────────────────────
ANCLAJE = dict(aps_mm2=500, fpu_mpa=1860, fraccion_tensor=0.6, d_tendon_mm=15, tau_tendon_lechada_kpa=2000,
               d_perforacion_mm=150, tau_lechada_terreno_kpa=200, fs_bulbo=2, bulbo_m=8)


@pytest.mark.parametrize("campo", list(ANCLAJE) + ["reaccion", "separacion", "inclinacion"])
@pytest.mark.parametrize("v", MALOS, ids=IDS)
def test_anclaje_no_cumple_con_datos_invalidos(campo, v):
    pos = dict(reaccion=100.0, separacion=2.0, inclinacion=15.0)
    kw = dict(ANCLAJE)
    if campo in pos:
        pos[campo] = v
    else:
        kw[campo] = v
    with pytest.raises(ValueError):
        anclaje(pos["reaccion"], pos["separacion"], pos["inclinacion"], **kw)


def test_anclaje_valido_igual_que_antes():
    a = anclaje(100.0, 2.0, 15.0, **ANCLAJE)
    assert a.cumple and all(math.isfinite(x) for x in (a.capacidad_tensor_kn, a.bulbo_requerido_m))


# ── #764: muro de contención ────────────────────────────────────────────────────────────────────────────────────────
G = GeometriaMuro(h_pantalla=3.0, h_zapata=0.5, t_corona=0.3, t_base=0.3, b_puntera=0.6, b_talon=1.6)
R = Relleno(gamma=18.0, phi_deg=30.0)
S = SueloApoyo(phi_deg=30.0, q_adm_kpa=200.0)


@pytest.mark.parametrize("v", MALOS, ids=IDS)
@pytest.mark.parametrize("cual", ["q_adm", "phi_suelo", "gamma_relleno", "b_talon", "dentellon_x", "gamma_c"])
def test_muro_estatico_rechaza_datos_invalidos(cual, v):
    g, r, s, kw = G, R, S, {}
    if cual == "q_adm":
        s = SueloApoyo(phi_deg=30.0, q_adm_kpa=v)
    elif cual == "phi_suelo":
        s = SueloApoyo(phi_deg=v, q_adm_kpa=200.0)
    elif cual == "gamma_relleno":
        r = Relleno(gamma=v, phi_deg=30.0)
    elif cual == "b_talon":
        g = GeometriaMuro(h_pantalla=3.0, h_zapata=0.5, t_corona=0.3, t_base=0.3, b_puntera=0.6, b_talon=v)
    elif cual == "dentellon_x":
        g = GeometriaMuro(h_pantalla=3.0, h_zapata=0.5, t_corona=0.3, t_base=0.3, b_puntera=0.6, b_talon=1.6,
                          dentellon_prof=0.5, dentellon_x=v)
    else:
        kw = dict(gamma_concreto=v)
    with pytest.raises(ValueError):
        verificar_estabilidad(g, r, s, **kw)


@pytest.mark.parametrize("v", MALOS, ids=IDS)
def test_muro_sismico_rechaza_entradas_invalidas(v):
    with pytest.raises(ValueError):
        verificar_estabilidad_sismica(G, R, S, v)
    with pytest.raises(ValueError):
        verificar_estabilidad_sismica(G, R, S, 0.2, ratio_kst=v)


def test_muro_valido_sin_cambios():
    r = verificar_estabilidad(G, R, S)
    assert r.empuje_kn_m == pytest.approx(36.75)
