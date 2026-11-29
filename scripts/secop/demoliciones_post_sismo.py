"""E0b (#397): contratos públicos de demolición y escombros desde el sismo del 2026-08-10 en la zona afectada.

Fuente: SECOP II, contratos electrónicos (datos.gov.co, dataset jbjy-vk9h), consulta pública y sin clave.
Privacidad: se piden solo columnas de la entidad contratante y del contrato; nunca nombre ni documento del
proveedor. El objeto del contrato queda en la caché local (gitignored) y no se publica: puede mencionar
direcciones o propietarios. Lo que se publica son agregados y valores unitarios cuando el objeto los declara.

Uso:  python -I scripts/secop/demoliciones_post_sismo.py   (escribe data/escombros/e0b_secop_demoliciones.json)
"""
from __future__ import annotations

import json
import re
import statistics
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
CACHE = AQUI / "_cache"
SALIDA = RAIZ / "data" / "escombros" / "e0b_secop_demoliciones.json"
BASE = "https://www.datos.gov.co/resource"
UA = {"User-Agent": "structai-research/0.1"}
FECHA_SISMO = "2026-08-10"
DEPARTAMENTOS = ["Valle del Cauca", "Risaralda", "Quindío", "Caldas", "Chocó"]
COLUMNAS = ["id_contrato", "nombre_entidad", "nit_entidad", "departamento", "ciudad", "orden", "tipo_de_contrato",
            "modalidad_de_contratacion", "estado_contrato", "objeto_del_contrato", "fecha_de_firma", "valor_del_contrato",
            "valor_pagado", "origen_de_los_recursos"]
PALABRAS = ["DEMOLI", "ESCOMBR", "RCD", "RESIDUOS DE CONSTRUCCI"]
EMERGENCIA = re.compile(r"SISMO|TERREMOTO|EMERGENCIA|CALAMIDAD|DESASTRE|URGENCIA MANIFIESTA", re.I)
ASBESTO = re.compile(r"ASBEST|FIBROCEMENTO|ETERNIT", re.I)
# cantidades declaradas en el objeto: "1.250 m2", "300 M3", "45 toneladas"
# reglas de actividad, en orden de precedencia: la primera que coincide clasifica el contrato
ACTIVIDADES = [
    ("no_relacionado", re.compile(r"SUMINISTRO DE COMBUSTIBLE|REDUCTORES|VALLAS|REPUESTOS|PODA|ROCER|SENSIBILIZACI|ADQUISICI[OÓ]N DE PREDIO|VERTIMIENTO", re.I)),
    ("apoyo_profesional", re.compile(r"SERVICIOS PROFESIONALES|APOYO A LA GESTI|INFORMES T[EÉ]CNICOS|INTERVENTOR", re.I)),
    ("aprovechamiento", re.compile(r"APROVECHAMIENTO|TRANSFORMACI|SEPARACI|CLASIFICACI|PUNTO LIMPIO", re.I)),
    ("alquiler_maquinaria", re.compile(r"ALQUILER|MAQUINARIA", re.I)),
    ("demolicion", re.compile(r"DEMOLI", re.I)),
    ("gestion_rcd", re.compile(r"ESCOMBR|RCD|RESIDUOS DE CONSTRUCCI", re.I)),
]
RCD_FRASE = re.compile(r"(RESIDUOS DE )?CONSTRUCCI[OÓ]N Y DEMOLICI[OÓ]N", re.I)
MONTO_AGOTABLE = re.compile(r"MONTO AGOTABLE|PRECIOS? UNITARIOS?|PRECIO UNITARIO", re.I)
OBRA_MIXTA = re.compile(r"CONSTRUCCI[OÓ]N DEL? NUEV|RECONSTRUCCI[OÓ]N DE MUROS|MANTENIMIENTO Y ADECUACI", re.I)
CANTIDAD = re.compile(r"(?<!VOLQUETA DE )(?<!VOLQUETAS DE )(\d{1,3}(?:[.\s]\d{3})*(?:,\d+)?|\d+(?:[.,]\d+)?)\s*(M2|M²|METROS CUADRADOS|M3|M³|METROS C[UÚ]BICOS|TON(?:ELADAS)?\b)", re.I)


def get(dataset: str, **params) -> list[dict]:
    url = f"{BASE}/{dataset}.json?" + urllib.parse.urlencode(params)
    for intento in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return json.load(r)
        except Exception as e:  # red o límite: reintento con espera, nunca se descarta en silencio
            print(f"  reintento {intento + 1} ({type(e).__name__})", flush=True)
            time.sleep(3 * (intento + 1))
    raise RuntimeError(f"fallo persistente en {dataset}")


def contratos() -> list[dict]:
    f = CACHE / "demoliciones_post_sismo.jsonl"
    if f.exists():
        return [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x]
    clave = " OR ".join(f"upper(objeto_del_contrato) like '%{p}%'" for p in PALABRAS)
    deptos = ",".join(f"'{d}'" for d in DEPARTAMENTOS)
    where = f"fecha_de_firma >= '{FECHA_SISMO}T00:00:00' AND departamento in ({deptos}) AND ({clave})"
    filas = get("jbjy-vk9h", **{"$select": ",".join(COLUMNAS), "$where": where, "$order": "id_contrato", "$limit": 5000})
    CACHE.mkdir(exist_ok=True)
    f.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in filas), encoding="utf-8")
    return filas


def _num(s: str) -> float:
    s = s.replace(" ", "")
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")
    return float(s)


def cantidades(objeto: str) -> dict[str, float]:
    out: dict[str, float] = defaultdict(float)
    for n, u in CANTIDAD.findall(objeto or ""):
        u = u.upper()
        clave = "m2" if u.startswith(("M2", "M²", "METROS CUA")) else "m3" if u.startswith(("M3", "M³", "METROS C")) else "t"
        out[clave] += _num(n)
    return dict(out)


def actividad(objeto: str) -> str:
    # "residuos de construcción y demolición" nombra el residuo, no la actividad de demoler
    texto = RCD_FRASE.sub("RCD", objeto or "")
    for nombre, patron in ACTIVIDADES:
        # el alquiler de maquinaria cuenta solo si es lo que abre el objeto
        if patron.search(texto[:120] if nombre == "alquiler_maquinaria" else texto):
            return nombre
    return "sin_clasificar"


def resumen(valores: list[float]) -> dict:
    if not valores:
        return {"n": 0}
    v = sorted(valores)
    return {"n": len(v), "min": v[0], "mediana": statistics.median(v), "max": v[-1], "suma": sum(v)}


def main() -> None:
    filas = contratos()
    vistos, unicos = set(), []
    for c in filas:
        if c["id_contrato"] not in vistos:
            vistos.add(c["id_contrato"])
            unicos.append(c)
    por_depto: dict[str, list[float]] = defaultdict(list)
    por_orden: dict[str, int] = defaultdict(int)
    por_modalidad: dict[str, int] = defaultdict(int)
    por_actividad: dict[str, list[float]] = defaultdict(list)
    emergencia, asbesto, agotable, mixta, unitarios = 0, 0, 0, 0, []
    for c in unicos:
        valor = float(c.get("valor_del_contrato") or 0)
        objeto = c.get("objeto_del_contrato") or ""
        por_depto[c["departamento"]].append(valor)
        por_orden[c.get("orden") or "sin dato"] += 1
        por_modalidad[c.get("modalidad_de_contratacion") or "sin dato"] += 1
        emergencia += bool(EMERGENCIA.search(objeto))
        asbesto += bool(ASBESTO.search(objeto))
        agotable += bool(MONTO_AGOTABLE.search(objeto))
        mixta += bool(OBRA_MIXTA.search(objeto))
        por_actividad[actividad(objeto)].append(valor)
        for unidad, q in cantidades(objeto).items():
            if q > 0 and valor > 0:
                unitarios.append({"id_contrato": c["id_contrato"], "departamento": c["departamento"], "unidad": unidad,
                                  "cantidad": q, "valor_cop": valor, "cop_por_unidad": valor / q,
                                  "menciona_emergencia": bool(EMERGENCIA.search(objeto))})
    salida = {
        "fuente": "SECOP II, contratos electrónicos (datos.gov.co jbjy-vk9h), consulta pública",
        "consultado": time.strftime("%Y-%m-%d"),
        "filtro": {"fecha_de_firma_desde": FECHA_SISMO, "departamentos": DEPARTAMENTOS,
                   "objeto_contiene_alguna": PALABRAS},
        "privacidad": "sin nombre ni documento de proveedor; el objeto del contrato no se publica",
        "contratos": len(unicos),
        "filas_duplicadas_descartadas": len(filas) - len(unicos),
        "valor_por_departamento_cop": {d: resumen(v) for d, v in sorted(por_depto.items())},
        "valor_total_cop": resumen([v for vs in por_depto.values() for v in vs]),
        "valor_por_actividad_cop": {a: resumen(v) for a, v in sorted(por_actividad.items())},
        "reglas_actividad": {n: p.pattern for n, p in ACTIVIDADES},
        "por_orden": dict(sorted(por_orden.items())),
        "por_modalidad": dict(sorted(por_modalidad.items(), key=lambda x: -x[1])),
        "objeto_menciona_emergencia_o_sismo": emergencia,
        "objeto_menciona_asbesto_o_fibrocemento": asbesto,
        "objeto_monto_agotable_o_precios_unitarios": agotable,
        "objeto_mixto_con_obra_nueva_o_reparacion": mixta,
        "valores_unitarios_declarados": unitarios,
        "advertencia": ("El valor del contrato suele incluir actividades distintas de la demolición (obra nueva, "
                        "transporte, interventoría). El valor unitario es valor total / cantidad declarada en el objeto: "
                        "es una cota superior del costo de demoler, no un precio de demolición."),
    }
    SALIDA.write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: salida[k] for k in ("contratos", "objeto_menciona_emergencia_o_sismo",
                                              "objeto_menciona_asbesto_o_fibrocemento")}, ensure_ascii=False))
    print(f"unitarios: {len(unitarios)}; salida en {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    sys.exit(main())
