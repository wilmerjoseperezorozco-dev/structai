"""Clave de una pregunta para las memorias de respuestas (#1530).

En ingeniería la mayúscula cambia el significado: M es momento y m es masa, MN no es mN, Γ no es γ. Por eso la clave
conserva la pregunta tal como se escribió. Solo une los espacios repetidos y la mayúscula de la primera palabra, y esa
última solo si es una de las que abren una pregunta (lista cerrada: «Cuál» y «cuál» son la misma; «Mmax» y «mmax», no).
Ante la duda no une: un fallo de la memoria cuesta una consulta; un acierto falso entrega la respuesta de otra pregunta.

No se usa NFKC: convierte 10⁻⁵ en 10−5 y m² en m2.
"""
from __future__ import annotations

import re

VERSION = 6   # subirla si cambian las reglas o el orden de la búsqueda (4: reparto y artículos fijos, #1540; 6: artículos completos y fórmulas oficiales, #1544): lo guardado antes deja de servirse

_ESPACIOS = re.compile(r"\s+")
_PRIMERA = re.compile(r"^([¿¡\s]*)([^\W\d_]+)(?=\s)")
_INICIOS = frozenset(
    "qué que cuál cual cuáles cuales cómo como cuánto cuanto cuánta cuanta cuántos cuantos cuántas cuantas dónde donde "
    "cuándo cuando quién quien el la los las un una en para según segun con por si necesito tengo quiero dame dime "
    "explica explícame calcula calcúlame calcule calcular determina determine diseña diseñe dimensiona dimensione "
    "verifica verifique revisa revise evalúa evalua estima estime convierte compara elabora optimiza".split())


def clave_pregunta(pregunta: str) -> str:
    texto = _ESPACIOS.sub(" ", pregunta.strip())
    m = _PRIMERA.match(texto)
    if m and m.group(2).lower() in _INICIOS:
        texto = m.group(1) + m.group(2).lower() + texto[m.end():]
    return texto
