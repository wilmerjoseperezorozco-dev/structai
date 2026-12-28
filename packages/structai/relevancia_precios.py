"""Qué filas de precios responden a la pregunta: sin palabras de relleno, sin filas mal leídas y sin casi duplicados (#528).

La base ordena por parecido de letras. Con la pregunta completa, «cuánto cuesta» y «Barranquilla» pesaban más que el producto.
Medido en scripts/evaluacion/busqueda_precios.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Optional

CONECTORES = frozenset("a al ante con de del e el en esta este la las lo los o para por que se segun si sin sobre su un una uno unos unas y".split())
RELLENO = CONECTORES | frozenset(
    "cuanto cuanta cuantos cuantas cuesta cuestan costaria costo costos costar vale valen valdria valor valores precio precios cobra cobran cobrar gana ganan "
    "sale salen como cual cuales es son seria estan tiene tienen necesito quiero quisiera saber dime dame busco me mi hoy actual actualmente ahora vigente "
    "promedio aproximado presupuesto presupuestar comprar compra barranquilla atlantico colombia pesos cop favor hola gracias".split())
UNIDADES = frozenset("metro metros cuadrado cuadrados cubico cubicos lineal lineales m2 m3 m² m³ ml kilo kilos kilogramo kg bulto saco unidad unidades pulgada pulgadas "
                     "galon litro dia dias hora horas mes tonelada amperios milimetros centimetros psi mpa".split())
_FILA_MAL_LEIDA = re.compile(r"(\d[\d.,]*\s+){3}|(\b\w ){6}")
_SIGLA = re.compile(r"\b(?:[a-zñ]\.\s?){2,}(?:[a-zñ]\b\.?)?", re.IGNORECASE)
_RAIZ = 5


def sin_tildes(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(c))


def es_sigla_con_puntos(t: str) -> bool:
    return bool(_SIGLA.fullmatch(t))


def _unir_siglas(t: str) -> str:
    """«A.C.P.M. BARRANQUILLA» → «ACPM BARRANQUILLA»."""
    return _SIGLA.sub(lambda m: re.sub(r"[.\s]", "", m.group()) + " ", t)


def nucleo(pregunta: str) -> str:
    """La pregunta sin palabras de relleno; si no queda nada, la pregunta original."""
    partes = [p.strip("¿?¡!.,;:()«»") for p in pregunta.split()]
    return " ".join(p for p in partes if p and sin_tildes(p) not in RELLENO) or pregunta


def _fichas(texto: str, grupos: dict[str, str]) -> list[str]:
    """Raíces de las palabras y números enteros («3000», «1/2», «10x20x40»); los sinónimos quedan con la misma ficha."""
    fichas: list[str] = []
    for t in re.findall(r"[a-zñ]+(?:-?\d+)?|\d+(?:[./:x]\d+)*", sin_tildes(_unir_siglas(texto)).replace("ñ", "n")):
        if t in CONECTORES or t in UNIDADES or (t.isalpha() and len(t) < 3):
            continue
        ficha = grupos.get(t) or grupos.get(t[:_RAIZ]) or (t[:_RAIZ] if t.isalpha() else t.replace("-", ""))
        if ficha not in fichas:
            fichas.append(ficha)
    return fichas


def mapa_sinonimos(grupos: list[list[str]]) -> dict[str, str]:
    """Primera palabra de cada sinónimo → ficha común del grupo."""
    return {sin_tildes(_unir_siglas(t)).split()[0][:_RAIZ]: f"<{i}>" for i, grupo in enumerate(grupos) for t in grupo}


def palabra_principal(pregunta: str) -> Optional[str]:
    """Primera palabra con contenido: suele ser el producto."""
    for p in nucleo(pregunta).split():
        s = sin_tildes(p)
        if s.isalpha() and len(s) >= 4 and s not in UNIDADES and s not in RELLENO:
            return p
    return None


def relevancia(pregunta: str, nombre: str, sinonimos: dict[str, str]) -> float:
    """0 a 1: parte de la pregunta que el nombre cubre (la palabra principal pesa doble) y parte del nombre que se preguntó."""
    q, n = _fichas(nucleo(pregunta), sinonimos), _fichas(nombre, sinonimos)
    if not q or not n:
        return 0.0
    pesos = {f: (2.0 if i == 0 else 1.0) for i, f in enumerate(q)}
    cubre = sum(p for f, p in pesos.items() if f in n) / sum(pesos.values())
    ajuste = sum(f in pesos for f in n) / len(n)
    inicio = 1.0 if n[0] == q[0] else 0.0
    valor = 0.65 * cubre + 0.25 * ajuste + 0.10 * inicio
    return valor * (0.3 if _FILA_MAL_LEIDA.search(nombre) else 1.0)


def sin_casi_duplicados(filas: list[dict], tolerancia: float = 0.01) -> list[dict]:
    """Deja una fila por producto, unidad, fuente y región cuando el precio cambia menos de 1 %."""
    vistos: dict[tuple, list[float]] = {}
    salida = []
    for f in filas:
        clave = (f.get("tipo"), sin_tildes(f["nombre"]).strip(), f.get("unidad"), f.get("tipo_fuente"), f.get("region"))
        precio = f.get("precio")
        if precio is not None:
            if any(abs(precio - x) <= tolerancia * max(abs(x), abs(precio)) for x in vistos.get(clave, [])):
                continue
            vistos.setdefault(clave, []).append(precio)
        salida.append(f)
    return salida
