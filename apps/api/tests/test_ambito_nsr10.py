"""Que un caso especial de la NSR-10 no se lea como la regla general (#1653). Sin base ni modelo."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))      # cache.py: si no está, el buscador queda sin nivel 1 para todos
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "packages" / "structai"))
import ambito_norma as am  # noqa: E402
import articulos_fijos as af  # noqa: E402
import complementos_nsr10 as k  # noqa: E402
import indice_local as il  # noqa: E402
import rag_multi_norma as r  # noqa: E402

C = "NSR-10 Título C — Concreto Estructural"


@pytest.mark.parametrize("seccion, dice", [
    ("C.21.1.4.2", "DMO y DES"), ("C.21.3.4.6", "moderada (DMO)"), ("C.21.10.1", "prefabricados"), ("C.21.1.1.7", "diseño sísmico"),
    ("C.23-C.7.12.2.1", "tanques"), ("C.22.2.3", "concreto simple"), ("C.18.11.2.1", "preesforzado"), ("C.15.11.5.4", "pilotes")])
def test_el_caso_especial_dice_su_ambito(seccion, dice):
    assert dice in am.ambito(C, seccion)


@pytest.mark.parametrize("norma, seccion", [(C, "C.1.1.1"), (C, "C.10.9.1"), (C, "C.2"), (C, None), ("CCP-14", "C.21.3"), ("NTC 121", "C.18"),
                                            ("NSR-10 Título A — Requisitos Generales", "A.6.4")])
def test_lo_general_y_lo_ajeno_no_se_marcan(norma, seccion):
    assert am.ambito(norma, seccion) is None


def test_titulos_con_un_solo_ambito():
    assert "uno y dos pisos" in am.ambito("NSR-10 Título E — Casas de Uno y Dos Pisos", "E.3.6 (Q&A)")
    assert "formados en frío" in am.ambito("NSR-10 Título F — Estructuras Metálicas", "F.4.7.7.5 (Tuberías)")
    assert am.ambito("NSR-10 Título F — Estructuras Metálicas", "F.2.6.1") is None


def test_el_modelo_ve_el_ambito_y_la_regla(monkeypatch):
    c = r.ChunkResult("1", C, "C.21.1.4.2", "f'c no menor que 21 MPa", 1.0, estado_vigencia="vigente")
    texto = r._format_chunk_context(c)
    assert "[Ámbito: solo concreto de pórticos especiales" in texto
    visto = {}
    monkeypatch.setattr(r, "_llamar_llm_con_respaldo", lambda m, **_: visto.update(p=m[0]["content"]) or "ok")
    r._generar_respuesta(texto, "¿f'c mínimo?")
    assert am.REGLA in visto["p"]
    r._generar_respuesta("[NSR-10 — C.1.1.1]\n17 MPa", "hola")
    assert am.REGLA not in visto["p"]


def _indice(tmp_path, textos):
    filas = [{"corpus": "nsr10", "id": str(i), "norma": C, "seccion": "s", "contenido": t, "motor": None, "norma_id": 1, "embedding": None}
             for i, t in enumerate(textos)]
    il.construir_archivo(filas, {}, tmp_path / "i.npz", {})
    return il.IndiceLocal.cargar(tmp_path / "i.npz")


def test_el_articulo_de_tanques_no_tapa_al_general(tmp_path):
    ix = _indice(tmp_path, ["NSR-10 Título C C.23-C.7.12.2.1 — tanques: 0.0030", "NSR-10 Título C C.7.12.2.1 — edificios: 0.0018"])
    assert [f.contenido[-6:] for f in ix.fragmentos_de_numerales(("C.7.12.2.1",))] == ["0.0018"]
    assert [f.contenido[-6:] for f in ix.fragmentos_de_numerales(("C.23-C.7.12.2.1",))] == ["0.0030"]


@pytest.mark.parametrize("q, primero", [
    ("recubrimiento mínimo de una losa", "C.7.7.1"), ("separación máxima de estribos en vigas", "C.11.4.5.1"),
    ("separación máxima de estribos en columnas", "C.7.10.5.2"), ("factor phi para flexión y cortante", "C.9.3.2.1"),
    ("fy máximo permitido para el diseño", "C.9.4"), ("espesor mínimo de un muro de concreto", "C.14.5.3.1"),
    ("columna fuerte viga débil", "C.21.3.6.2"), ("cuantía mínima de una zapata", "C.10.5.4"), ("cuantía mínima de una losa maciza", "C.7.12.2.1"),
    ("resistencia al cortante del concreto en vigas", "C.11.2.1.1"), ("cortante por punzonamiento en zapatas", "C.11.11.2.1"),
    ("cuántos cilindros hay que tomar por vaciado", "C.5.6.2.1"), ("aceptación de la resistencia del concreto", "C.5.6.3.3"),
    ("tamaño máximo de tuberías embebidas en columnas", "C.6.3.4")])
def test_preguntas_comunes_traen_el_articulo_general(q, primero):
    assert next(iter(af.numerales_para(q))) == primero


@pytest.mark.parametrize("q", [
    "recubrimiento de la guadua", "separación de estribos en vigas de madera", "fy del perfil de acero estructural A36 límite", "espesor mínimo de muros de contención de concreto",
    "factor phi de un anclaje a cortante", "cuánto cuesta un cilindro de concreto", "cuantía mínima de una losa de piscina", "ensayos de suelos, cuántos por sondeo"])
def test_los_temas_no_se_meten_donde_no_son(q):
    assert af.numerales_para(q) == {}


def test_formulas_mal_guardadas_se_corrigen():
    assert "0.1*Av*Fv/(Aa*Fa)" in k.corregir("(T<T0, T0=0.1*Aa*Fa/(Av*Fv), ecuacion A.2.6-6")
    assert k.corregir("Lmin = Mo*t/Ap (ecuación E.3.6-1)").startswith("Lmin = Mo*Ap/t")
    assert k.corregir("Ta = Ct·h^α") == "Ta = Ct·h^α"


@pytest.mark.parametrize("q, dato", [("carga viva de escaleras en vivienda", "3.0 kN/m²"), ("carga viva para parqueaderos", "2.5 kN/m²"),
                                     ("número mínimo de sondeos para un edificio", "4 de 15 m"), ("longitud mínima de muros en casas de uno y dos pisos", "Mo·Ap/t")])
def test_tablas_que_el_buscador_no_encuentra(q, dato):
    assert any(dato in texto for _, texto in k.ausentes_para(q).values())
