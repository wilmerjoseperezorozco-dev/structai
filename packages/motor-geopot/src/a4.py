"""NSR-10 Apéndice A-4: Aa, Av, Ae, Ad por municipio (datos locales, sin conexión).

Fuente: data/nsr10_a4_municipios.json, generado por scripts/ingesta/nsr10/generar_snapshot_a4.py
(texto original Decreto 926 de 2010 + 29 modificaciones del Decreto 092 de 2011 + Supía por el Decreto 1711 de 2021;
idéntico a la tabla nsr10_apendice_a4_municipios de Supabase: 1.117 municipios). Guamal sin resolver (#189).

Zonas (A.2.3): Baja = Aa y Av ≤ 0,10; Alta = Aa o Av > 0,20; Intermedia = el resto.
Módulo autónomo (solo biblioteca estándar) para poder cargarse desde otros paquetes.
"""
from __future__ import annotations

import json
import unicodedata
from functools import lru_cache
from pathlib import Path

RUTA = Path(__file__).resolve().parents[1] / "data" / "nsr10_a4_municipios.json"

# Capacidad mínima de disipación de energía por zona (Título A; verificado para estructuras de acero en F.3.2.1.1,
# mismo esquema A.3 para concreto: C.1.1.9.1). Debe confirmarse con el sistema estructural y grupo de uso reales.
CAPACIDAD_MINIMA = {"Baja": "DMI", "Intermedia": "DMO", "Alta": "DES"}


class MunicipioNoEncontrado(LookupError, ValueError):   # ValueError: es un dato inválido de la solicitud, y así cada router responde 422
    pass


def _norm(t: str) -> str:
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode("ascii").lower().strip()


@lru_cache(maxsize=1)
def _datos() -> dict:
    return json.loads(RUTA.read_text(encoding="utf-8"))


def zona_por_coeficientes(aa: float, av: float) -> str:
    """A.2.3.1 a A.2.3.3."""
    if aa > 0.20 or av > 0.20:
        return "Alta"
    if aa <= 0.10 and av <= 0.10:
        return "Baja"
    return "Intermedia"


def _letras(t: str) -> str:
    return "".join(x for x in _norm(t) if x.isalnum())


def contradiccion(departamento: str | None, municipio: str | None, codigo_dane: str | None) -> str | None:
    """Motivo por el que el código DANE no es del municipio o departamento dados; None si concuerdan o el código no existe (#357).

    Vale el nombre corto («Cartagena» por «Cartagena de Indias»)."""
    f = next((x for x in _datos()["municipios"] if x["codigo"] == codigo_dane), None) if codigo_dane else None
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


def buscar(municipio: str | None = None, departamento: str | None = None, codigo: str | None = None) -> dict:
    """Devuelve la fila A-4 del municipio. Exige departamento (o código DANE) si el nombre es ambiguo."""
    filas = _datos()["municipios"]
    if codigo:
        motivo = contradiccion(departamento, municipio, codigo)      # #135: antes ganaba el código en silencio
        if motivo:
            raise MunicipioNoEncontrado(motivo)
        for f in filas:
            if f["codigo"] == codigo:
                return _con_meta(f)
        raise MunicipioNoEncontrado(f"Código DANE {codigo} no está en el Apéndice A-4")
    if not municipio:
        raise ValueError("Indique municipio o codigo")
    n = _norm(municipio)
    hallados = [f for f in filas if _norm(f["municipio"]) == n]
    if departamento:
        hallados = [f for f in hallados if _norm(f["departamento"]) == _norm(departamento)]
    if not hallados:
        raise MunicipioNoEncontrado(f"Municipio '{municipio}' no está en el Apéndice A-4 (nombre exacto, sin tildes opcional)")
    if len(hallados) > 1:
        op = ", ".join(f"{f['municipio']} ({f['departamento']}, {f['codigo']})" for f in hallados)
        raise MunicipioNoEncontrado(f"Nombre ambiguo; indique departamento o código: {op}")
    return _con_meta(hallados[0])


def _con_meta(f: dict) -> dict:
    d = _datos()
    zona = zona_por_coeficientes(f["aa"], f["av"])
    return {**f, "zona_calculada": zona, "capacidad_minima": CAPACIDAD_MINIMA[zona], "fuente": d["fuente"], "vigencia": d["vigencia"]}


_PENDIENTE = "Reportada por fuente secundaria (#76); falta verificar el decreto"
# Código DANE → (ciudad, estado, referencia). Fuente: verificación del issue #76 (2026-09-30).
MICROZONIFICACION = {
    "11001": ("Bogotá D. C.", "verificada", "Decreto Distrital 523 de 2010 (16 zonas de respuesta sísmica)"),
    "05001": ("Medellín", "verificada", "Decreto municipal que reglamenta A.2.4 y A.2.6 (sustituye el Decreto 33 de 1998)"),
    "76001": ("Cali", "reportada_sin_verificar", _PENDIENTE),
    "17001": ("Manizales", "reportada_sin_verificar", _PENDIENTE),
    "66001": ("Pereira", "reportada_sin_verificar", _PENDIENTE),
    "63001": ("Armenia", "reportada_sin_verificar", _PENDIENTE),
    "19001": ("Popayán", "reportada_sin_verificar", _PENDIENTE),
    "68001": ("Bucaramanga", "reportada_sin_verificar", _PENDIENTE),
}


def aviso_microzonificacion(codigo: str | None) -> list[str]:
    """A.2.9: donde hay microzonificación adoptada, el espectro nacional no es el exigido (#76)."""
    mz = MICROZONIFICACION.get(codigo or "")
    if mz is None:
        return []
    if mz[1] == "verificada":
        return [f"{mz[0]} tiene microzonificación sísmica adoptada ({mz[2]}). Por A.2.9 REEMPLAZA a A.2.4 y A.2.6: este "
                "espectro nacional NO es el exigido allí; use el de la zona de respuesta del predio."]
    return [f"Para {mz[0]} se reporta una microzonificación sísmica que aún no está verificada en StructAI. Si está "
            "adoptada por decreto, por A.2.9 reemplaza a este espectro: confírmela con la alcaldía antes de diseñar."]
