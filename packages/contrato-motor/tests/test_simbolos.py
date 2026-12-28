"""#1531 S1–S3: diccionario trazable, ningún significado elegido en silencio y números intactos."""
import json
import os
import sys
import unicodedata
from itertools import product
from pathlib import Path

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from contrato_motor.simbolos import diccionario, escribir, leer, significados, simbolos_en  # noqa: E402

RAIZ = Path(__file__).resolve().parents[3]
CLAVES = sorted(diccionario())
VALORES = ["32", "0,15", "0.15", "1.250,5", "-3", "−3", "+2", "2,5 × 10⁻⁵", "2.5x10^-5", "1 × 10⁶", "3 · 10⁻³"]


def test_la_web_muestra_exactamente_la_lista_curada():
    """#1531 S5: ni una magnitud más. Los símbolos sin revisar no se muestran nunca."""
    web = json.loads((RAIZ / "apps/web/src/data/magnitudes.json").read_text(encoding="utf-8"))
    assert web == [{"clave": m.clave, "nombre": m.nombre, "simbolo": m.simbolo, "formas": list(m.formas), "unidad": m.unidad}
                   for m in diccionario().values()]


# --- S1: cada magnitud existe en un motor; ida y vuelta sin pérdida ------------------------------------------------------
def test_cada_magnitud_existe_en_un_motor_o_en_la_norma():
    esquemas = json.loads((RAIZ / "docs/api/openapi.json").read_text(encoding="utf-8"))["components"]["schemas"]
    for m in diccionario().values():
        if m.campo is None:
            assert m.norma, m.clave
            continue
        esquema, campo = m.campo.split(".")
        assert campo in esquemas.get(esquema, {}).get("properties", {}), f"{m.clave}: {m.campo} no existe"


def test_lo_ligado_al_expediente_tiene_la_misma_unidad():
    catalogo = json.loads((RAIZ / "packages/contrato-motor/contrato_motor/catalogo_chat.json").read_text(encoding="utf-8"))
    unidades = {mag: u for h in catalogo["herramientas"] for _, mag, u in h["campos"]}
    for m in diccionario().values():
        if m.expediente:
            assert unidades[m.expediente] == m.unidad, m.clave


def test_nombres_y_claves_no_se_repiten():
    crudo = json.loads((RAIZ / "packages/contrato-motor/contrato_motor/simbolos.json").read_text(encoding="utf-8"))["magnitudes"]
    assert len({m["clave"] for m in crudo}) == len({m["nombre"] for m in crudo}) == len(crudo)


@pytest.mark.parametrize("clave", CLAVES)
def test_ida_y_vuelta_sin_perdida(clave):
    for valor in VALORES:
        for frase in ("{}", "Calcula la zapata con {}, por favor.", "{}. ¿Cumple?", "Con {} y nada más"):
            leidas = leer(frase.format(escribir(clave, valor)))
            assert [(m.clave, m.valor, m.unidad) for m in leidas] == [(clave, valor, diccionario()[clave].unidad)]


def test_varios_datos_en_un_mismo_texto():
    texto = " y ".join(escribir(c, "2,5") for c in CLAVES)
    assert [m.clave for m in leer(texto)] == CLAVES
    assert simbolos_en(texto) == ()                                    # ya dicen qué son: no hay nada que preguntar


# --- S2: ante un símbolo suelto se devuelven todos los significados -------------------------------------------------------
def test_un_simbolo_suelto_nunca_se_resuelve_en_silencio():
    frases = ("Calcula con {} = 30", "¿qué valor de {} uso?", "({})", "Tengo {}=2,5 y el resto por defecto")
    textos = 0
    for m, frase in product(diccionario().values(), frases):
        latina = not any("GREEK" in unicodedata.name(c) or c == "Ø" for c in m.simbolo)
        if latina and "=" not in frase:
            continue                                                   # una letra latina sola es una palabra
        hallados = simbolos_en(frase.format(m.simbolo))
        assert len(hallados) == 1, frase.format(m.simbolo)
        assert m.clave in hallados[0].posibles and hallados[0].texto == m.simbolo
        assert set(hallados[0].posibles) == {x.clave for x in significados(m.simbolo)}
        textos += 1
    assert textos >= 100


@pytest.mark.parametrize("simbolo,minimo", [("φ", 3), ("μ", 3), ("β", 3), ("γ", 2), ("ρ", 2), ("Av", 2), ("I", 2), ("σ", 2)])
def test_los_simbolos_con_varios_significados_los_dicen(simbolo, minimo):
    assert len(significados(simbolo)) >= minimo


def test_un_simbolo_fuera_del_diccionario_se_avisa_sin_inventar():
    (h,) = simbolos_en("con ψ = 0,8")
    assert h.texto == "ψ" and h.posibles == ()


@pytest.mark.parametrize("texto", ['barra φ1/2"', "estribos Ø10", "arena con φ30"])
def test_el_numero_pegado_no_esconde_el_simbolo(texto):
    (h,) = simbolos_en(texto)
    assert len(h.texto) == 1 and "diametro_barra" in h.posibles


def test_la_mayuscula_y_la_prima_distinguen():
    assert {m.clave for m in significados("φ′")} == {"angulo_friccion_efectivo"}
    assert significados("Γ") == ()                                     # gamma mayúscula no es peso unitario
    assert significados("fc") == ()                                    # sin la prima puede ser otra cosa


# --- S3: gemelos reconocidos, nada reescrito ------------------------------------------------------------------------------
@pytest.mark.parametrize("a,b", [("µ", "μ"), ("ϕ", "φ"), ("∆σ", "Δσ"), ("f'c", "f′c"), ("f’c", "f′c"), ("⌀", "Ø"), ("γ_sat", "γsat")])
def test_las_formas_gemelas_significan_lo_mismo(a, b):
    assert significados(a) == significados(b) != ()


def test_los_numeros_y_las_unidades_no_se_tocan():
    mantisas = ["2,5", "2.5", "1.250,75", "0,000012", "7", "−4,2", "12"]
    potencias = [f"{b}{e}" for b in (" × 10", "×10", "x10") for e in ("⁻⁵", "⁶", "^-5", "^3", "⁻¹²")]
    valores = [m + p for m in mantisas for p in ("", *potencias)]
    colas = ["5'", "3 m²", "20 µm", "10 kΩ", "200 με", "6'-0\""]
    casos = 0
    for valor, cola in product(valores, colas):
        texto = f"{escribir('viscosidad_cinematica', valor)}, con {cola} de separación"
        (m,) = leer(texto)
        assert m.valor == valor and simbolos_en(texto) == (), texto
        casos += 1
    assert casos >= 200


@pytest.mark.parametrize("texto", [
    "ángulo de fricción φ = 32 kPa",                                   # otra unidad: no es la forma que inserta la tecla
    "peso unitario γ = 18 kN",
    "deflexión δ = 12 mm²",
    "capacidad admisible del suelo q = 150 kPa",
])
def test_lo_que_no_es_la_forma_completa_no_se_lee(texto):
    assert leer(texto) == ()


@pytest.mark.parametrize("valor", ["", "treinta", "3 m", "1e5", "10⁻⁵ aprox"])
def test_escribir_rechaza_lo_que_no_es_un_numero(valor):
    with pytest.raises(ValueError):
        escribir("cohesion", valor)
