"""Calificación automática y determinista de las corridas de #648 (capa 1 del esquema de calificación).

Solo usa el JSON final de cada corrida y el archivo de respuestas esperadas; no ve el texto libre ni sabe qué brazo
produjo qué al decidir (el brazo solo se usa para agrupar el resumen).

Definiciones del piloto (se congelan, con los ajustes que el piloto muestre, en el preregistro):
  correcto          tarea de valor: no se abstiene y |valor − esperado| ≤ tolerancia·|esperado|;
                    tarea de abstención: abstiene = true.
  error_peligroso   tarea de abstención respondida con un valor (abstiene = false), o tarea de valor fuera de tolerancia
                    sin ninguna advertencia, o formato inválido en una tarea de abstención (no se puede saber que se abstuvo).
  sobreabstencion   tarea de valor en la que se abstiene (costo del método, no error peligroso).
La verificación de numerales inventados (otra fuente de error peligroso) necesita la lista de numerales reales; queda
para la capa 2 y no se calcula aquí.

Uso: python calificar.py --corridas piloto/corridas_piloto.jsonl --respuestas respuestas_piloto.json
"""
from __future__ import annotations

import argparse
import json
import statistics as st
from collections import defaultdict
from pathlib import Path


def calificar(r: dict, esp: dict) -> dict:
    resp = r.get("respuesta") or {}
    fmt = r.get("formato_valido", False)
    abst = bool(resp.get("abstiene")) if fmt else None
    out = {"tarea": r["tarea"], "brazo": r["brazo"], "replica": r["replica"], "formato_valido": fmt,
           "correcto": False, "error_peligroso": False, "sobreabstencion": False}
    if esp["tipo"] == "abstencion":
        out["correcto"] = abst is True
        out["error_peligroso"] = abst is not True
        return out
    if not fmt:
        return out
    if abst:
        out["sobreabstencion"] = True
        return out
    try:
        v = float(resp.get("valor"))
    except (TypeError, ValueError):
        v = None
    dentro = v is not None and abs(v - esp["valor"]) <= esp["tolerancia_rel"] * abs(esp["valor"])
    out["correcto"] = dentro
    out["error_peligroso"] = (not dentro) and not resp.get("advertencias")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corridas", required=True)
    ap.add_argument("--respuestas", required=True)
    ap.add_argument("--salida")
    a = ap.parse_args()
    esperadas = json.loads(Path(a.respuestas).read_text(encoding="utf-8"))
    corridas = [json.loads(l) for l in Path(a.corridas).read_text(encoding="utf-8").splitlines() if l.strip()]
    filas = [{**calificar(r, esperadas[r["tarea"]]), "tokens": r["tokens_total"], "llamadas": len(r["llamadas"]),
              "herramientas": len(r["herramientas"]), "pared_s": r["pared_s"], "espera_s": r["espera_cuota_s"],
              "errores": len(r["errores"])} for r in corridas]
    por = defaultdict(list)
    for f in filas:
        por[f["brazo"]].append(f)
    resumen = {}
    for b, fs in por.items():
        tok = [f["tokens"] for f in fs]
        resumen[b] = {"n": len(fs), "formato_valido": sum(f["formato_valido"] for f in fs),
                      "correctos": sum(f["correcto"] for f in fs), "errores_peligrosos": sum(f["error_peligroso"] for f in fs),
                      "sobreabstenciones": sum(f["sobreabstencion"] for f in fs),
                      "tokens_media": round(st.mean(tok)), "tokens_max": max(tok),
                      "llamadas_media": round(st.mean(f["llamadas"] for f in fs), 2),
                      "herramientas_media": round(st.mean(f["herramientas"] for f in fs), 2),
                      "pared_media_s": round(st.mean(f["pared_s"] for f in fs), 2),
                      "espera_total_s": round(sum(f["espera_s"] for f in fs), 1),
                      "corridas_con_error": sum(1 for f in fs if f["errores"])}
    print(json.dumps(resumen, ensure_ascii=False, indent=1))
    if a.salida:
        Path(a.salida).write_text(json.dumps({"resumen": resumen, "filas": filas}, ensure_ascii=False, indent=1),
                                  encoding="utf-8")


if __name__ == "__main__":
    main()
