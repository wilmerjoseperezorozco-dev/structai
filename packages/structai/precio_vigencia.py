"""Vigencia y plausibilidad de los precios que el chat le muestra al usuario.

Por que existe (hallazgo 2026-11-06): el chat mostro "A.C.P.M. BARRANQUILLA
$3.732 COP/gl, captura 2026-08-08". Dos fallas distintas:

1. `fecha_captura` de TODAS las filas de apu_insumos_referencia es 2026-08-08:
   es la fecha en que se CARGO el archivo a StructAI, no la fecha del precio.
   Algunas fuentes son archivos antiguos (p. ej. "APU (08-11-17).xlsx"). El
   usuario leia esa fecha como la vigencia del precio.
2. El precio de un combustible estaba ~3x por debajo del valor oficial
   (ACPM Barranquilla ~$11.291/gl en nov-2026 segun MinEnergia/CREG, citado
   por Portafolio). La aritmetica del pipeline era correcta (costo de linea
   $821 / 0.22 gl = $3.731,82): el dato de origen era viejo.

Este modulo es puro (sin red ni base de datos) para poder probarse solo.
"""
from __future__ import annotations

import math
import re
from datetime import date
from typing import Optional

# Fuentes cuya fecha SI es la del dato: INVIAS publica una edicion fechada
# ("2026-1" va en el nombre de la fuente), el catalogo IAD trae su periodo y
# los proveedores de ferreteria se consultan en linea. El resto (catalogo
# precios de referencia, contratos y cotizaciones reales cargados desde archivos) solo
# tiene la fecha de carga.
_PREFIJOS_FECHA_REAL = ("invias_regional", "catalogo_iad_mipymes", "proveedor_")

# Año del PRECIO, no de la carga, para las fuentes en que se conoce (#528). El catálogo base es de 2018 y sin actualizar:
# de 2018 a 2026 los insumos no subieron parejo, así que un solo factor también sesga.
ANIO_PRECIO = {
    "catalogo_structai": 2018,
    "referencia_nacional": 2018,
    "contrato_real_pto_colombia_2016": 2016,
    "contrato_real_triple_a_acometidas": 2017,
    "contrato_real_pto_colombia_calle15": 2019,
    "historico_mano_obra_medidores_2019": 2019,
    "cotizacion_real_cerca_seguridad": 2024,
    "contrato_real_mano_obra_atlantico": 2026,
}
ANIOS_HASTA_HISTORICO = 2                 # más viejo que esto frente a la carga: se presenta como histórico

# Piso de plausibilidad para combustibles, en COP por galon. Es un PISO, no un
# precio: el nominal de los combustibles en Colombia solo ha subido, asi que
# cualquier valor por debajo es dato desactualizado. Referencias verificadas
# (2026, MinEnergia/CREG via prensa): ACPM Barranquilla ~$10.951 (ene) a
# ~$11.291 (nov); gasolina corriente ~$16.126 (ene). Revisar cada ano.
PISO_COMBUSTIBLE_COP_GL = 8_000.0
# Precio de referencia publicado para diciembre de 2026 (MinEnergia, sin cambio frente a noviembre; Circular CREG 381 de
# 2026). Sin el, el chat decia que el dato guardado no servia y no daba ninguno. Lleva su fecha: revisar cada mes.
REFERENCIA_ACPM = "$11.291/gl en Barranquilla, precio de referencia de diciembre de 2026"
_RE_ACPM = re.compile(r"\b(a\.?\s?c\.?\s?p\.?\s?m\.?|di[eé]sel)(?!\w)", re.IGNORECASE)

_RE_COMBUSTIBLE = re.compile(r"\b(a\.?\s?c\.?\s?p\.?\s?m\.?|di[eé]sel|gasolina)\b", re.IGNORECASE)
_RE_UNIDAD_GALON = re.compile(r"^(gl|gal|galon|galón|galones)\.?$", re.IGNORECASE)


def fecha_es_de_carga(tipo_fuente: Optional[str]) -> bool:
    """True si `fecha_captura` de esa fuente es la fecha de carga a StructAI y
    no la fecha del precio."""
    if not tipo_fuente:
        return True
    return not tipo_fuente.startswith(_PREFIJOS_FECHA_REAL)


def _fecha_iso(fecha: Optional[str]) -> Optional[date]:
    """None si no es una fecha real: «sin fecha» reventaba y «2026-99-99» pasaba por válida (#1598)."""
    try:
        return date.fromisoformat(str(fecha)[:10])
    except ValueError:
        return None


def etiqueta_fecha(tipo_fuente: Optional[str], fecha: Optional[str]) -> str:
    """Texto de fecha honesto para el contexto del LLM y para la tarjeta de
    fuentes. Nunca presenta una fecha de carga como fecha del precio."""
    anio, dia = ANIO_PRECIO.get(tipo_fuente or ""), _fecha_iso(fecha)
    if anio is not None:
        if dia and 0 <= dia.year - anio <= ANIOS_HASTA_HISTORICO:      # cargado antes de su propio año: la fecha no sirve
            return f"precio de {anio}"
        return f"precio de {anio}, histórico: para presupuestar hace falta una cotización vigente"
    if not dia:
        return "fecha del precio: no registrada"
    if fecha_es_de_carga(tipo_fuente):
        return (f"cargado en StructAI: {fecha} (la fecha real del precio NO esta registrada; "
                "puede ser de anos anteriores)")
    return f"fecha: {fecha}"


def advertencia_plausibilidad(nombre: str, unidad: Optional[str], precio: Optional[float]) -> Optional[str]:
    """Aviso cuando un precio es implausible. Hoy cubre combustibles por galon."""
    if precio is None or not unidad or not _RE_UNIDAD_GALON.match(unidad.strip()):
        return None
    if _RE_COMBUSTIBLE.search(nombre) and precio < PISO_COMBUSTIBLE_COP_GL:
        referencia = f". Usar en su lugar: {REFERENCIA_ACPM}; cambia por ciudad y estacion" if _RE_ACPM.search(nombre) else ""
        return (f"precio de combustible por debajo de ${PISO_COMBUSTIBLE_COP_GL:,.0f}/gl, claramente "
                f"desactualizado; NO usarlo. El precio vigente lo publican MinEnergia y la CREG{referencia}")
    return None


def precio_utilizable(precio: Optional[float], precio_solo_mano_obra: Optional[float]) -> bool:
    """Un precio 0 (o ausente sin mano de obra) no es un precio: son filas
    placeholder, p. ej. 'A.C.P.M. BOGOTA' = 0 guardado con region Barranquilla."""
    return any(p is not None and math.isfinite(p) and p > 0 for p in (precio, precio_solo_mano_obra))
