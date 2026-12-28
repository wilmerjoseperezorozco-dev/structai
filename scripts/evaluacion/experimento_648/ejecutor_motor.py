"""Ejecuta un motor de StructAI en un proceso aparte (#648).

Cada paquete de motor se importa como `src`, así que dos motores no caben en el mismo proceso: el arnés llama a este
script una vez por llamada a la herramienta `ejecutar_motor`.

Entrada por stdin (JSON): {"motor": str, "entrada": dict, "sin_reglas": bool}
Salida por stdout (JSON): {"ok": true, "resultado": ...} o {"ok": false, "error": str, "tipo": str}

`sin_reglas=true` es el brazo A−R: se vacía el registro de reglas de abstención ANTES de importar el motor, así que
ni las reglas consultadas por el motor ni sus advertencias llegan a la salida. La validación de dominio propia del motor
(rangos de pydantic, comprobaciones escritas en el código) se mantiene: A−R quita las reglas, no los motores.

Uso aparte: `python ejecutor_motor.py --esquema` imprime el catálogo compacto que ve el modelo.
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
PAQUETES = RAIZ / "packages"

# nombre → (paquete, módulo, clase de solicitud o None, función, descripción para el modelo)
MOTORES = {
    "caudal_regional": ("motor-aquai", "src.caudal_regional", "SolicitudCaudalRegional", "caudal_regional",
                        "Caudal máximo de tamizaje por caudal específico regional calibrado con estaciones IDEAM "
                        "(Colombia), T = 2, 5, 10, 25 o 50 años."),
    "licuacion_spt": ("motor-licuacion", "src.contrato_api", "SolicitudLicuacionSPT", "licuacion_spt_contrato",
                      "Potencial de licuación con SPT (Boulanger e Idriss 2014 por defecto): FS por estrato, FS mínimo y LPI."),
    "capacidad_portante": ("motor-geotecnia", "src.portante", None, "capacidad_portante_general",
                           "Capacidad portante última q_ult (kPa) de zapata con factores de Vesić. Argumentos: c_kpa, "
                           "phi_deg, gamma_kn_m3, B_m, L_m (null = corrida), Df_m, nivel_freatico_m (null = sin agua), "
                           "gamma_sat_kn_m3 (opcional)."),
    "diafragma_r_piso": ("motor-analisis", "src.diafragma_r_piso", "SolicitudRPiso", "verificar_r_piso",
                         "Indicador R_piso: si la hipótesis de diafragma rígido puede errar en edificios con muros."),
}

OMITIR = {"memoria_calculo"}          # salidas enormes que no caben en la cuota por minuto


def _limpiar(x):
    if isinstance(x, dict):
        return {k: _limpiar(v) for k, v in x.items() if k not in OMITIR}
    if isinstance(x, list):
        return [_limpiar(v) for v in x]
    return x


def _preparar(sin_reglas: bool) -> None:
    sys.path.insert(0, str(PAQUETES / "contrato-motor"))
    if sin_reglas:
        from contrato_motor import abstencion
        abstencion.cargar_reglas = lambda: ()


def _cargar(nombre: str):
    paquete, modulo, clase, funcion, _ = MOTORES[nombre]
    sys.path.insert(0, str(PAQUETES / paquete))
    m = importlib.import_module(modulo)
    return m, (getattr(m, clase) if clase else None), getattr(m, funcion)


def _tipo(p: dict, defs: dict) -> str:
    if "$ref" in p:
        return p["$ref"].split("/")[-1]
    if "anyOf" in p:
        return "|".join(_tipo(q, defs) for q in p["anyOf"])
    if p.get("type") == "array":
        return f"lista[{_tipo(p.get('items', {}), defs)}]"
    if "enum" in p:
        return "/".join(map(str, p["enum"]))
    if "const" in p:
        return str(p["const"])
    return p.get("type", "?")


def _resumir(esquema: dict, defs: dict) -> str:
    req = set(esquema.get("required", []))
    partes = []
    for k, p in esquema.get("properties", {}).items():
        lim = "".join(f" {s}{p[c]}" for c, s in (("minimum", "≥"), ("exclusiveMinimum", ">"), ("maximum", "≤"),
                                                ("exclusiveMaximum", "<")) if c in p)
        partes.append(f"{k}{'' if k in req else '?'}:{_tipo(p, defs)}{lim}")
    return "{" + ", ".join(partes) + "}"


def catalogo() -> dict:
    """Catálogo compacto: nombre → descripción y campos de entrada (los subtipos van aparte)."""
    salida = {}
    for nombre, (_, _, clase, _, desc) in MOTORES.items():
        if clase is None:
            salida[nombre] = desc
            continue
        _preparar(False)
        _, Clase, _ = _cargar(nombre)
        esq = Clase.model_json_schema()
        defs = esq.get("$defs", {})
        texto = desc + " Entrada: " + _resumir(esq, defs)
        for d, e in defs.items():
            if "properties" in e:
                texto += f" {d}=" + _resumir(e, defs)
        salida[nombre] = texto
        for k in [k for k in sys.modules if k == "src" or k.startswith("src.")]:
            del sys.modules[k]
        sys.path.pop(0)
    return salida


def ejecutar(pedido: dict) -> dict:
    nombre = pedido.get("motor")
    if nombre not in MOTORES:
        return {"ok": False, "tipo": "MotorDesconocido", "error": f"No existe el motor {nombre!r}. Disponibles: {sorted(MOTORES)}"}
    _preparar(bool(pedido.get("sin_reglas")))
    try:
        _, Clase, f = _cargar(nombre)
        entrada = pedido.get("entrada") or {}
        r = f(Clase(**entrada)) if Clase else f(**entrada)
        r = r.model_dump() if hasattr(r, "model_dump") else r
        return {"ok": True, "resultado": _limpiar(r)}
    except Exception as e:                       # el error del motor es información para el agente
        return {"ok": False, "tipo": type(e).__name__, "error": str(e)[:1500]}


if __name__ == "__main__":
    if "--esquema" in sys.argv:
        print(json.dumps(catalogo(), ensure_ascii=False, indent=1))
    else:
        print(json.dumps(ejecutar(json.loads(sys.stdin.read())), ensure_ascii=False, default=str))
