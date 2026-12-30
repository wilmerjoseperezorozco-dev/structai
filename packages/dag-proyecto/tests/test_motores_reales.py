"""Cadena real orquestador → análisis → zapata sobre el DAG (#150)."""
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ.parent / "contrato-motor"))

from dag_proyecto import Orquestador, motores
from dag_proyecto.motores import PARAMETROS_REQUERIDOS, nodos_estructurales

PROYECTO = dict(
    luces_m=[6.0], alturas_piso_m=[3.0], carga_muerta_kn_m=22.0, carga_viva_kn_m=8.0, calidad_concreto="3000",
    fy_mpa=420.0, recubrimiento_mm=40.0, municipio="Pereira", departamento="Risaralda", codigo_dane=None, perfil_suelo="D",
    grupo_uso="I", capacidad="DES", deposito_o_bodega=None, columnas_mm=[400.0, 500.0], b_mm=[300.0, 350.0], h_mm=[500.0, 600.0],
    E_mpa=21000.0, q_adm_kpa=250.0, profundidad_desplante_m=1.5, peso_unitario_relleno_kn_m3=17.0,
    asentamiento_max_mm=25.0, ks_kn_m3=None, fc_mpa=21.0,
)


@pytest.fixture(scope="module")
def corrida():
    o = Orquestador(nodos_estructurales(), norma_version="NSR-10 (Decreto 926/2010)")
    return o, o.ejecutar(PROYECTO)


@pytest.mark.cadena("orquestador", "motor-analisis", "motor-concreto")
def test_la_cadena_recorre_los_tres_motores_en_orden(request, monkeypatch):
    """Evidencia de la cadena en docs/coherencia_motores.json: se comprueba qué paquetes se usan de verdad, no solo la marca."""
    usados, cargar = [], motores._cargar
    monkeypatch.setattr(motores, "_cargar", lambda carpeta, alias: (usados.append(carpeta), cargar(carpeta, alias))[1])
    a = Orquestador(nodos_estructurales(), norma_version="NSR-10 (Decreto 926/2010)").ejecutar(PROYECTO)
    en_orden = list(dict.fromkeys(reversed(usados)))[::-1]        # último uso de cada paquete: el orquestador también carga concreto
    assert tuple(en_orden) == request.node.get_closest_marker("cadena").args
    assert a["analisis"].entradas == (a["orquestador"].id,) and a["analisis"].id in a["zapata"].entradas


def test_la_cadena_produce_los_tres_artefactos_con_linaje(corrida):
    _, a = corrida
    assert set(a) == {"orquestador", "analisis", "zapata"}
    assert a["analisis"].entradas == (a["orquestador"].id,)
    assert set(a["zapata"].entradas) == {a["orquestador"].id, a["analisis"].id}


def test_la_zapata_toma_su_carga_de_la_reaccion_del_analisis(corrida):
    _, a = corrida
    rd = a["analisis"].resultado["valor"]["reaccion_base_max_kn"]
    assert a["zapata"].resultado["valor"]["P_serv_kn"] == pytest.approx(rd["D"] + rd["L"])
    assert a["zapata"].resultado["valor"]["P_u_kn"] == pytest.approx(1.2 * rd["D"] + 1.6 * rd["L"])


def test_cada_artefacto_conserva_el_contrato_de_salida(corrida):
    _, a = corrida
    for art in a.values():
        r = art.resultado
        assert isinstance(r["en_borde_dominio"], bool) and r["aviso_responsabilidad_profesional"] and r["supuestos"]


def test_cambiar_solo_el_suelo_recalcula_unicamente_la_zapata(corrida):
    o, a1 = corrida
    a2 = o.ejecutar({**PROYECTO, "q_adm_kpa": 300.0})
    assert a2["orquestador"].id == a1["orquestador"].id and a2["analisis"].id == a1["analisis"].id
    assert a2["zapata"].id != a1["zapata"].id


def test_mas_carga_viva_no_reduce_la_zapata(corrida):
    o, a1 = corrida
    a2 = o.ejecutar({**PROYECTO, "carga_viva_kn_m": 16.0})
    assert a2["zapata"].resultado["valor"]["P_u_kn"] > a1["zapata"].resultado["valor"]["P_u_kn"]


def test_parametro_ausente_falla_citando_la_clave():
    o = Orquestador(nodos_estructurales(), norma_version="x")
    for clave in ("E_mpa", "q_adm_kpa", "perfil_suelo"):
        with pytest.raises(ValueError, match=clave):
            o.ejecutar({k: v for k, v in PROYECTO.items() if k != clave})


def test_los_parametros_declarados_cubren_el_proyecto():
    assert set(PARAMETROS_REQUERIDOS) <= set(PROYECTO)


def test_la_zapata_recibe_el_peso_de_vigas_y_columnas(corrida):
    """Equilibrio a mano: las reacciones D suman (D + viga)·luz por piso + las columnas; y la zapata avisa que no lleva sismo."""
    _o, a = corrida
    s, p = a["orquestador"].resultado["valor"], PROYECTO
    r = a["analisis"].resultado["valor"]["casos"]["D"]["reacciones"]
    gamma = 2400 * 9.8 / 1000                              # B.3.2: concreto reforzado, 2400 kg/m³
    c, w_viga = s["c_mm"] / 1000, gamma * s["b_mm"] * s["h_mm"] / 1e6
    luz, nx, n = sum(p["luces_m"]), len(p["luces_m"]) + 1, len(p["alturas_piso_m"])
    esperado = (p["carga_muerta_kn_m"] + w_viga) * luz * n + gamma * c * c * sum(p["alturas_piso_m"]) * nx
    assert sum(x[1] for x in r.values()) == pytest.approx(esperado, rel=1e-6)
    assert any("no la use como zapata definitiva" in x.lower() for x in a["zapata"].resultado["advertencias"])


def test_la_version_del_nodo_es_la_huella_de_su_codigo(monkeypatch, tmp_path):
    """Un motor corregido no puede seguir sirviendo el artefacto guardado con el código viejo."""
    from dag_proyecto import motores as m
    antes = m.version_nodo("zapata")
    assert antes != m.version_nodo("analisis") and len(antes) == 24
    raiz = tmp_path / "packages"
    for sub in (*m._FUENTES["zapata"], "contrato-motor/contrato_motor"):
        (raiz / sub).mkdir(parents=True)
    f = raiz / "motor-concreto" / "src" / "zapata.py"
    f.write_text("K = 1\n", encoding="utf-8")
    monkeypatch.setattr(m, "_PAQUETES", raiz)
    m.version_nodo.cache_clear()
    v1 = m.version_nodo("zapata")
    f.write_text("K = 2\n", encoding="utf-8")
    m.version_nodo.cache_clear()
    v2 = m.version_nodo("zapata")
    m.version_nodo.cache_clear()
    assert v1 != v2


def test_la_huella_de_los_datos_no_se_trunca(monkeypatch):
    """#150: dos contenidos cuyas huellas solo coinciden en los 8 primeros caracteres son versiones distintas."""
    from dag_proyecto import motores as m
    versiones = []
    for cola in ("a", "b"):
        monkeypatch.setattr(m, "huella_de_archivos", lambda *_r, **_k: "0" * 8 + cola * 56)
        m.version_nodo.cache_clear()
        versiones.append(m.version_nodo("orquestador"))
    m.version_nodo.cache_clear()
    assert versiones[0][:32] != versiones[1][:32] and versiones[0][32:] != versiones[1][32:]


def test_bodega_llega_al_diseno_y_cambia_su_artefacto_709(corrida):
    o, a = corrida
    b = o.ejecutar({**PROYECTO, "deposito_o_bodega": True})
    assert b["orquestador"].id != a["orquestador"].id
    texto = " ".join(b["orquestador"].resultado["supuestos"])
    assert "bodega" in texto and texto != " ".join(a["orquestador"].resultado["supuestos"])
