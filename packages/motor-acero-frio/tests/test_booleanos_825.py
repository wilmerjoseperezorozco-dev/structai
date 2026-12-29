"""#825: ninguna función pública del dominio acepta un booleano como magnitud, en ninguno de sus argumentos numéricos."""
import importlib
import inspect
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

ae, ar, ca, co, di, el, fl, mi, se = (importlib.import_module(f"src.{m}") for m in (
    "ancho_efectivo", "arrugamiento", "contrato_api", "combinada", "distorsional", "elementos", "flexion", "miembros",
    "seccion"))
G = se.GeometriaC(H=200.0, B=75.0, D=20.0, t=2.0)
PERFIL = ca.PerfilC(H_mm=200.0, B_mm=75.0, D_mm=20.0, t_mm=2.0, Fy_MPa=340.0, Fu_MPa=450.0)
E, MU = 203000.0, 0.3

VALIDAS = [
    (ae.esfuerzo_pandeo_critico, dict(k=4.0, w=70.0, t=2.0, E=E, mu=MU)),
    (ae.factor_esbeltez, dict(f=300.0, fcr=500.0)),
    (ae.factor_reduccion, dict(lam=0.9)),
    (ae.ancho_efectivo, dict(k=4.0, f=300.0, w=70.0, t=2.0, E=E, mu=MU)),
    (ae.ancho_efectivo_rigidizado, dict(f=300.0, w=70.0, t=2.0, E=E, mu=MU)),
    (ae.ancho_efectivo_no_rigidizado, dict(f=300.0, w=20.0, t=2.0, E=E, mu=MU)),
    (ar.alfa_voladizo, dict(Lo=300.0, h=190.0, t=2.0)),
    (ar.interaccion_flexion_arrugamiento, dict(Pu=1.0, Mu=1.0, Pn=10.0, Mnxo=10.0)),
    (co.coeficiente_cm, dict(M1_sobre_M2=0.5, traslacion_nudos=False)),
    (co.flexo_compresion_uniaxial, dict(Pu=1.0, Mux=1.0, phi_Pn=100.0, phi_Pno=120.0, phi_Mnx=100.0, PEX=500.0, Cmx=0.85)),
    (co.flexo_tension_uniaxial, dict(Tu=1.0, Mux=1.0, phi_Tn=100.0, phi_b_Mnx=100.0, phi_b_Mnxt=100.0)),
    (di.factor_beta_flexion, dict(L=300.0, Lm=600.0, M1_sobre_M2=0.5)),
    (di.distorsional_flexion_c, dict(g=G, Fy=340.0, Lm=600.0, kphi=0.0, E=E)),
    (di.distorsional_compresion_c, dict(g=G, Fy=340.0, Lm=600.0, kphi=0.0, E=E)),
    (el.alma_gradiente, dict(f1=300.0, f2=-200.0, w=190.0, t=2.0, ho=200.0, bo=75.0, E=E, mu=MU)),
    (el.no_rigidizado_gradiente, dict(f1=300.0, f2=200.0, w=18.0, t=2.0, E=E, mu=MU)),
    (el.no_rigidizado_uniforme, dict(f=300.0, w=18.0, t=2.0, E=E, mu=MU)),
    (fl.resistencia_flexion_c, dict(g=G, Fy=340.0, E=E, mu=MU)),
    (fl.modulo_efectivo_a_esfuerzo, dict(g=G, f_comp=300.0, E=E, mu=MU)),
    (fl.coeficiente_cb, dict(Mmax=10.0, MA=5.0, MB=10.0, MC=5.0)),
    (fl.resistencia_ltb_c, dict(g=G, Fy=340.0, KyLy=2000.0, KtLt=2000.0, Cb=1.0, E=E, mu=MU)),
    (fl.interaccion_flexion_cortante, dict(Mu=1.0, Vu=1.0, phi_Mnxo=10.0, phi_Vn=10.0)),
    (mi.resistencia_tension, dict(Ag=500.0, An=450.0, Fy=340.0, Fu=450.0)),
    (mi.coeficiente_kv, dict(a_sobre_h=1.5)),
    (mi.resistencia_cortante, dict(h=190.0, t=2.0, Fy=340.0, kv=5.34)),
    (mi.esfuerzo_nominal_compresion, dict(Fy=340.0, Fe=500.0)),
    (mi.fe_flexo_torsional, dict(sigma_ex=500.0, sigma_t=300.0, xo=40.0, ro=90.0)),
    (mi.area_efectiva_compresion_c, dict(g=G, f=300.0, E=E, mu=MU)),
    (mi.resistencia_compresion_c, dict(g=G, Fy=340.0, KxLx=2000.0, KyLy=2000.0, KtLt=2000.0, E=E, mu=MU)),
    (se.GeometriaC, dict(H=200.0, B=75.0, D=20.0, t=2.0)),
    (se.propiedades_brutas, dict(nodos=[(0.0, 0.0), (0.0, 100.0), (50.0, 100.0)], t=2.0)),
    (ca.flexion_perfil_c, dict(perfil=PERFIL, Lm_mm=600.0, kphi_N=0.0, KyLy_mm=2000.0, KtLt_mm=2000.0, Cb=1.0,
                                 aleta_comprimida_arriostrada=False)),
    (ca.cortante_perfil_c, dict(perfil=PERFIL, a_sobre_h=1.5)),
    (ca.tension_perfil_c, dict(perfil=PERFIL, An_mm2=500.0)),
    (ca.compresion_perfil_c, dict(perfil=PERFIL, KxLx_mm=2000.0, KyLy_mm=2000.0, KtLt_mm=2000.0, Lm_mm=600.0)),
]


def _llamada(f, kw):
    """Completa los argumentos obligatorios numéricos que falten con 1,0 (caso None = todos)."""
    kw = dict(kw or {})
    for n, p in inspect.signature(f).parameters.items():
        if n not in kw and p.default is inspect.Parameter.empty:
            kw[n] = 1.0
    return {k: v for k, v in kw.items() if k in inspect.signature(f).parameters}


CASOS = [(f, _llamada(f, kw), n) for f, kw in VALIDAS for n, v in _llamada(f, kw).items() if isinstance(v, float)]


@pytest.mark.parametrize("f,kw", [(f, _llamada(f, kw)) for f, kw in VALIDAS], ids=lambda x: getattr(x, "__name__", ""))
def test_la_llamada_de_control_es_valida(f, kw):
    f(**kw)


@pytest.mark.parametrize("f,kw,arg", CASOS, ids=[f"{f.__name__}-{n}" for f, _, n in CASOS])
def test_rechaza_booleano(f, kw, arg):
    for b in (True, False):
        with pytest.raises((ValueError, TypeError)):
            f(**{**kw, arg: b})
