"""Salida con contrato uniforme de motor-concreto (#130): zapata aislada y talud de excavación."""
import pytest
from pydantic import ValidationError

from src.contrato_api import SolicitudTalud, SolicitudZapata, disenar_zapata_contrato, evaluar_talud_contrato


def _zapata(**kw):
    base = dict(c1_mm=400, c2_mm=400, P_serv=800.0, P_u=1100.0, q_adm_kpa=200.0, profundidad_desplante_m=1.5,
                peso_unitario_relleno_kn_m3=17.0, asentamiento_max_mm=25.0, ks_kn_m3=None, fc_mpa=21.0, fy_mpa=420.0)
    base.update(kw)
    return SolicitudZapata(**base)


def _talud(**kw):
    base = dict(altura_m=5.0, angulo_deg=45.0, gamma_kn_m3=18.0, c_kpa=15.0, phi_deg=28.0, prof_freatico_m=None,
                sobrecarga_kpa=0.0, kh=0.0, estado="diseno")
    base.update(kw)
    return SolicitudTalud(**base)


def test_zapata_devuelve_el_contrato_completo():
    r = disenar_zapata_contrato(_zapata())
    assert r.valor["Lx_m"] > 0 and r.valor["h_mm"] >= 300 and r.valor["cumple_verificaciones_ejecutadas"] is True
    assert r.valor["cumple"] is None   # #677: sin ks ni geotecnia el asentamiento no se evaluó
    assert r.unidad_si and r.ecuacion and "NSR-10" in r.referencia_normativa
    assert isinstance(r.en_borde_dominio, bool) and r.aviso_responsabilidad_profesional
    assert any("q_adm" in s for s in r.supuestos)


def test_zapata_sin_ks_declara_que_no_verifica_asentamiento():
    r = disenar_zapata_contrato(_zapata(ks_kn_m3=None))
    assert any("asentamiento" in s.lower() and "no" in s.lower() for s in r.supuestos)


def test_zapata_exige_datos_del_suelo_sin_defectos():
    with pytest.raises(ValidationError):
        SolicitudZapata(c1_mm=400, c2_mm=400, P_serv=800.0, P_u=1100.0, q_adm_kpa=200.0, fc_mpa=21.0, fy_mpa=420.0)


def test_zapata_sin_solucion_lanza_valueerror():
    with pytest.raises(ValueError, match="NSR-10"):
        disenar_zapata_contrato(_zapata(P_serv=9e5, P_u=1.2e6, q_adm_kpa=50.0))


def test_zapata_mas_carga_no_reduce_el_volumen_de_concreto():
    v = [disenar_zapata_contrato(_zapata(P_serv=p, P_u=1.4 * p)).valor["volumen_concreto_m3"] for p in (400.0, 800.0, 1600.0)]
    assert v[0] <= v[1] <= v[2]


def test_talud_devuelve_contrato_y_fs_coherente_con_la_tabla():
    r = evaluar_talud_contrato(_talud())
    assert r.valor["fs"] > 0 and r.valor["fs_requerido"] == pytest.approx(1.5)
    assert not r.valor["en_borde_busqueda"]
    assert r.valor["cumple"] == (r.valor["fs"] >= r.valor["fs_requerido"])
    assert "H.2.4" in r.referencia_normativa and "Bishop" in r.ecuacion


def test_talud_sin_prof_estrato_firme_declara_la_cota_asumida():
    r = evaluar_talud_contrato(_talud())
    assert any("1,2" in s and "estrato" in s for s in r.supuestos)


def test_talud_sin_nivel_freatico_declara_ausencia_de_agua():
    assert any("agua" in s.lower() for s in evaluar_talud_contrato(_talud()).supuestos)


def test_talud_fs_decrece_con_la_pendiente():
    fs = [evaluar_talud_contrato(_talud(angulo_deg=a)).valor["fs"] for a in (30.0, 40.0, 50.0, 60.0)]
    assert all(a >= b for a, b in zip(fs, fs[1:]))


def test_talud_estado_invalido_lanza_valueerror():
    with pytest.raises(ValueError):
        evaluar_talud_contrato(_talud(estado="otro"))


def test_talud_marca_borde_cuando_el_fs_esta_cerca_del_requerido():
    r = evaluar_talud_contrato(_talud())
    esperado = abs(r.valor["fs"] / r.valor["fs_requerido"] - 1) < 0.05 or r.valor["en_borde_busqueda"]
    assert r.en_borde_dominio is esperado


def _talud_borde(**kw):
    # φ = 0 con sismo: el FS baja al profundizar el círculo (#824)
    return _talud(**{**dict(altura_m=6.0, angulo_deg=30.0, c_kpa=30.0, phi_deg=0.0, kh=0.1), **kw})


def test_talud_en_borde_de_busqueda_no_cumple_aunque_fs_supere_el_requerido():
    r = evaluar_talud_contrato(_talud_borde())
    assert r.valor["en_borde_busqueda"] and r.valor["fs"] >= r.valor["fs_requerido"]
    assert r.valor["cumple"] is False and r.valor["estado"] == "no_evaluable_borde_busqueda"
    assert any("prof_estrato_firme_m" in a for a in r.advertencias)


def test_el_borde_era_no_conservador_con_estrato_mas_profundo():
    defecto = evaluar_talud_contrato(_talud_borde()).valor["fs"]
    profundo = evaluar_talud_contrato(_talud_borde(prof_estrato_firme_m=18.0)).valor
    assert profundo["fs"] < defecto


def test_estados_del_talud_son_excluyentes():
    for kw in ({}, dict(c_kpa=2.0, phi_deg=20.0, angulo_deg=60.0)):
        v = evaluar_talud_contrato(_talud(**kw)).valor
        assert not v["en_borde_busqueda"]
        assert v["estado"] == ("cumple" if v["fs"] >= v["fs_requerido"] else "no_cumple")
        assert v["cumple"] == (v["estado"] == "cumple")


# ── #1056: agua en la grieta de tracción ───────────────────────────────────────────────────────────────────────────
def _talud_cohesivo(**kw):
    return _talud(**{**dict(altura_m=6.0, angulo_deg=60.0, c_kpa=25.0, phi_deg=20.0, prof_estrato_firme_m=6.0), **kw})


def test_grieta_llena_baja_el_fs_y_lo_declara():
    seca = evaluar_talud_contrato(_talud_cohesivo()).valor
    llena = evaluar_talud_contrato(_talud_cohesivo(grieta_llena_agua=True))
    assert seca["profundidad_grieta_m"] > 0 and seca["agua_grieta_m"] == 0
    assert llena.valor["agua_grieta_m"] == pytest.approx(llena.valor["profundidad_grieta_m"])
    assert llena.valor["fs"] < seca["fs"]
    assert any("empuje hidrostático" in s for s in llena.supuestos)


def test_nivel_freatico_que_corta_la_grieta_la_llena_en_parte():
    seca = evaluar_talud_contrato(_talud_cohesivo())
    z = seca.valor["profundidad_grieta_m"]
    con_agua = evaluar_talud_contrato(_talud_cohesivo(prof_freatico_m=round(z / 2, 3))).valor
    assert con_agua["agua_grieta_m"] == pytest.approx(z - round(z / 2, 3))
    bajo = evaluar_talud_contrato(_talud_cohesivo(prof_freatico_m=z + 1.0)).valor
    assert bajo["agua_grieta_m"] == 0


def test_grieta_seca_avisa_que_vale_solo_sin_agua():
    r = evaluar_talud_contrato(_talud_cohesivo())
    assert any("SECA" in s and "grieta_llena_agua" in s for s in r.supuestos)

# ── #1057: contacto con cargas últimas ───────────────────────────────────────────────────────────────────────────
def test_zapata_no_se_disena_con_despegue_ultimo():
    from src.zapata import CargasZapata, Suelo, verificar
    from src.viga import Materiales
    c = CargasZapata(P_serv=500.0, P_u=600.0, My_u=900.0)        # e_u = 1,5 m en una zapata de 2 m: q mín última < 0
    s = Suelo(q_adm_kpa=300.0, profundidad_desplante_m=1.0, peso_unitario_relleno_kn_m3=17.0)
    z = verificar(2.0, 2.0, 500.0, 400.0, 400.0, c, s, Materiales(fc=21.0, fy=420.0))
    v = [x for x in z.verificaciones if x.norma == "C.15.4 (contacto)"][0]
    assert z.q_min_ult < 0 and v.cumple is False and z.cumple is False


def test_zapata_disenada_tiene_contacto_ultimo():
    r = disenar_zapata_contrato(_zapata(My_u=300.0, My_serv=200.0))
    assert r.valor["q_min_ult_kpa"] >= 0

# ── #1083: campos desconocidos se rechazan ───────────────────────────────────────────────────────────────────────
def test_zapata_rechaza_un_momento_mal_escrito():
    from pydantic import ValidationError
    with pytest.raises(ValidationError, match="Mx_ser"):
        _zapata(Mx_ser=80.0)


def test_talud_rechaza_un_campo_mal_escrito():
    from pydantic import ValidationError
    with pytest.raises(ValidationError, match="prof_freatica_m"):
        _talud(prof_freatica_m=1.0)
