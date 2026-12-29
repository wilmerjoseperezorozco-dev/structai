"""
Módulo NSR-10: zona de amenaza sísmica y coeficientes Aa, Av, Ae, Ad por municipio (Apéndice A-4).

Antes este módulo traía una tabla por departamento con valores que no coincidían con el Apéndice A-4 en ninguna de
las capitales; en varias la zona quedaba por debajo de la real (p. ej. Villavicencio y Yopal salían «Intermedia» y son
«Alta»). Ahora todo sale de a4.py (data/nsr10_a4_municipios.json, 1.117 municipios con los decretos modificatorios).

La NSR-10 asigna los coeficientes por municipio, no por departamento: si solo se da un departamento se devuelve el
rango de sus municipios y se pide el municipio.
"""
from __future__ import annotations

from typing import Optional

from . import a4

# Nombres con que la gente escribe municipios cuyo nombre oficial en el A-4 es distinto.
_ALIAS_CODIGO = {"bogota": "11001", "bogota d.c.": "11001", "bogota dc": "11001", "bogota d. c.": "11001"}


def _fila_municipio(f: dict) -> dict:
    return {"tipo": "municipio", "codigo_dane": f["codigo"], "municipio": f["municipio"],
            "departamento": f["departamento"], "aa": f["aa"], "av": f["av"], "ae": f.get("ae"), "ad": f.get("ad"),
            "zona": f["zona_calculada"], "capacidad_minima": f["capacidad_minima"],
            "modificado_por": f.get("modificado_por"), "fuente": f["fuente"], "vigencia": f["vigencia"]}


def _municipios_de(departamento: str) -> list[dict]:
    n = a4._norm(departamento).replace(" de ", " ")
    return [f for f in a4._datos()["municipios"] if a4._norm(f["departamento"]).replace(" de ", " ") == n]


def _letras(t: str) -> str:
    return "".join(x for x in a4._norm(t) if x.isalnum())


def contradiccion(departamento: Optional[str], municipio: Optional[str], codigo_dane: Optional[str]) -> Optional[str]:
    """Motivo por el que el código DANE no es del municipio o departamento dados; None si concuerdan o el código no existe (#357).

    Vale el nombre corto («Cartagena» por «Cartagena de Indias»)."""
    f = next((x for x in a4._datos()["municipios"] if x["codigo"] == codigo_dane), None) if codigo_dane else None
    if f is None:
        return None
    if municipio:
        a, b = _letras(municipio), _letras(f["municipio"])
        if not a or (a not in b and b not in a):
            return f"El código DANE {codigo_dane} es de {f['municipio']} ({f['departamento']}), no de {municipio}: corrija uno de los dos."
    if departamento:
        a, b = _letras(departamento), _letras(f["departamento"])
        # a Bogotá se la ubica con frecuencia en Cundinamarca; por compatibilidad el campo también admite el municipio
        if not (a and (b.startswith(a) or a.startswith(b) or a in _letras(f["municipio"]))) and not (
                codigo_dane == "11001" and a == "cundinamarca"):
            return f"El código DANE {codigo_dane} es de {f['municipio']} ({f['departamento']}), no de {departamento}: corrija uno de los dos."
    return None


def zona_sismica(departamento: Optional[str] = None, municipio: Optional[str] = None,
                 codigo_dane: Optional[str] = None) -> dict:
    """Coeficientes A-4 del municipio, o el rango del departamento si no se da municipio."""
    motivo = contradiccion(departamento, municipio, codigo_dane)
    if motivo:
        return {"error": motivo}
    try:
        if codigo_dane or municipio:
            codigo = codigo_dane or _ALIAS_CODIGO.get(a4._norm(municipio or ""))
            if codigo:
                return _fila_municipio(a4.buscar(codigo=codigo))
            return _fila_municipio(a4.buscar(municipio=municipio, departamento=departamento))
    except (a4.MunicipioNoEncontrado, ValueError) as e:
        return {"error": str(e)}
    if not departamento:
        return {"error": "Indique municipio, código DANE o departamento."}
    # Compatibilidad: antes se aceptaba el nombre de la capital en este campo.
    alias = _ALIAS_CODIGO.get(a4._norm(departamento))
    if alias:
        return _fila_municipio(a4.buscar(codigo=alias))
    filas = _municipios_de(departamento)
    if not filas:
        try:
            return _fila_municipio(a4.buscar(municipio=departamento))
        except (a4.MunicipioNoEncontrado, ValueError):
            return {"error": f"'{departamento}' no es un departamento ni un municipio del Apéndice A-4 de la NSR-10."}
    zonas = {"Baja": 0, "Intermedia": 0, "Alta": 0}
    for f in filas:
        zonas[a4.zona_por_coeficientes(f["aa"], f["av"])] += 1
    d = a4._datos()
    return {"tipo": "departamento", "departamento": filas[0]["departamento"], "municipios": len(filas),
            "municipios_por_zona": zonas,
            "aa_min": min(f["aa"] for f in filas), "aa_max": max(f["aa"] for f in filas),
            "av_min": min(f["av"] for f in filas), "av_max": max(f["av"] for f in filas),
            "requiere_municipio": sum(1 for v in zonas.values() if v) > 1,
            "mensaje": "La NSR-10 asigna Aa y Av por municipio (Apéndice A-4): indique el municipio.",
            "fuente": d["fuente"], "vigencia": d["vigencia"]}


def listar_zonas() -> dict:
    """Municipios por zona de amenaza sísmica, en total y por departamento (Apéndice A-4)."""
    d = a4._datos()
    por_depto: dict[str, dict[str, int]] = {}
    totales = {"alta": 0, "intermedia": 0, "baja": 0}
    for f in d["municipios"]:
        z = a4.zona_por_coeficientes(f["aa"], f["av"]).lower()
        por_depto.setdefault(f["departamento"], {"alta": 0, "intermedia": 0, "baja": 0})[z] += 1
        totales[z] += 1
    return {"totales_municipios": totales, "por_departamento": dict(sorted(por_depto.items())),
            "criterio": "A.2.3: Baja si Aa y Av ≤ 0,10; Alta si Aa o Av > 0,20; Intermedia el resto",
            "fuente": d["fuente"], "vigencia": d["vigencia"]}
