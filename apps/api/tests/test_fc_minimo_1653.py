"""f'c mínimo (#1653): la norma da 17 MPa en general y 21 MPa en elementos sísmicos, y al modelo solo le llegaba el segundo."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "packages" / "structai"))
import articulos_fijos as af  # noqa: E402
import complementos_nsr10 as k  # noqa: E402
import indice_local as il  # noqa: E402
import rag_multi_norma as r  # noqa: E402

PREGUNTA = "Cual es la resistencia minima a la compresion f'c que exige la NSR-10 para el concreto estructural?"


@pytest.mark.parametrize("q", [
    PREGUNTA, "¿Qué f'c mínimo permite la norma para concreto estructural?", "¿Puedo usar concreto de 14 MPa en las columnas de una casa?",
    "resistencia mínima del concreto según NSR-10", "¿Un concreto de 2500 psi cumple la NSR-10?",
    "Cual es la resistencia minima a la compresion del concreto para estructuras DES o DMO?",
    "f'c mínimo para pórticos DES", "¿Cuál es el f’c mínimo para un edificio de 8 pisos en Barranquilla?"])
def test_trae_el_minimo_general_y_el_sismico(q):
    assert list(af.numerales_para(q)) == ["C.1.1.1", "C.21.1.4.2"]


@pytest.mark.parametrize("q", [
    "resistencia mínima a cortante del concreto en una viga", "f'c mínimo del concreto expuesto a cloruros", "resistencia mínima del mortero de pega",
    "¿cuándo se acepta un cilindro de concreto de 21 MPa?", "resistencia mínima del concreto de un pilote", "¿cuánto cuesta un concreto de 21 MPa?",
    "f'c mínimo en columnas de confinamiento de mampostería", "resistencia promedio requerida f'cr mínima del concreto",
    "recubrimiento mínimo del concreto", "resistencia mínima al fuego de un muro de concreto", "¿qué porcentaje de la resistencia mínima del concreto permite retirar el apuntalamiento?",
    "deriva máxima permitida en pórticos de concreto", "f'cr mínima"])
def test_no_entra_donde_rige_otro_articulo(q):
    assert "C.1.1.1" not in af.numerales_para(q)


def test_al_modelo_le_llega_cada_minimo_con_su_caso(tmp_path, monkeypatch):
    textos = ["NSR-10 Título C C.1.1.1 — no debe ser inferior a 17 MPa", "El Apéndice C-D contiene disposiciones para el anclaje",
              "NSR-10 Título C C.21.1.4.2 — no debe ser menor que 21 MPa. Se exime a las estructuras hasta"]
    filas = [{"corpus": "nsr10", "id": str(i), "norma": "NSR-10 Título C", "seccion": f"s{i}", "contenido": t, "motor": None,
              "norma_id": 1, "embedding": None} for i, t in enumerate(textos)]
    il.construir_archivo(filas, {}, tmp_path / "i.npz", {})
    idx = il.IndiceLocal.cargar(tmp_path / "i.npz")
    monkeypatch.setattr(r, "_indice_local", lambda: idx)
    a, b = r._con_articulos_fijos(PREGUNTA, [], 10)
    assert a.contenido.startswith("[Aplica a: todo concreto estructural, caso general]") and "17 MPa" in a.contenido
    assert "no depende del número de pisos" in a.contenido and "Capítulo C.4" in a.contenido
    assert "Apéndice" not in a.contenido                                          # el comentario que sigue en la base sobra
    assert b.contenido.startswith("[Aplica a: solo pórticos especiales") and "hasta tres pisos" in b.contenido


def test_si_la_respuesta_solo_da_21_se_agrega_el_general():
    dicho = "La NSR-10 exige 21 MPa (C.21.1.4.2)."
    assert "17 MPa" in af.completar(PREGUNTA, dicho) and af.completar(PREGUNTA, dicho).startswith(dicho)
    completa = "17 MPa en general (C.1.1.1) y 21 MPa en pórticos especiales (C.21.1.4.2)."
    assert af.completar(PREGUNTA, completa) == completa


def test_los_resumenes_propios_equivocados_llevan_su_correccion():
    s = "NSR-10 / ACI 318 — Resistencia mínima y conformidad del concreto"
    n = k.notas("NSR-10 (Título C) / ACI 318 — Conformidad de resistencia del concreto", s, "zona BAJA 17.5 MPa; promedio de 2 cilindros", 1500)
    assert "17 MPa para todo concreto estructural" in n and "TRES ensayos" in n
    z = k.notas("NSR-10 (Título A)", "NSR-10 — Zonificación sísmica por departamento", "BAJA (Aa<0.15g)", 0)      # aun sin cupo para fórmulas
    assert k.notas("NSR-10 (Título C)", s, "17 MPa para todo concreto estructural; cada promedio de 3 ensayos", 1500) == ""        # base corregida
    assert "hasta 0.10" in z and "no son texto de la norma" in z
