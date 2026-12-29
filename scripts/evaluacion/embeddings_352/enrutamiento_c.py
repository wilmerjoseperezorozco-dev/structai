"""Enmienda 1 de #352: si C cumple R1, ¿se puede usar e5-small también en el enrutador (C-todo) o solo en la búsqueda
(C-búsqueda, dos modelos en memoria)?

Sobre las 96 preguntas del E1 (dataset_e1.jsonl de #169, rama eval/golden-sabotaje), igual que V1 de e1_enrutador.py:
producción actual (MiniLM) frente a C-todo (el enrutador contrastivo recalculado con e5-small sobre SUS MISMOS
ejemplos, sin cambiar el procedimiento ni el umbral). Admisible si no empeora el aceptable en más de 2 preguntas y no
agrega callejones (terminar en vulnerabilidad_vivienda sin que fuera lo esperado). Se informa también la RAM."""
from __future__ import annotations

import importlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tuberia  # noqa: E402,F401  (corta la red y prepara el entorno)
from comun import RAIZ, SALIDA  # noqa: E402

import motor_router_contrastivo as mrc  # noqa: E402
import plugins_chat  # noqa: E402
import rag_multi_norma as r  # noqa: E402
import sgc_amenaza_sismica  # noqa: E402

sys.path.insert(0, str(RAIZ / "packages" / "eval-stats" / "src"))
from estadistica import mcnemar_exacto  # noqa: E402

DATASET = Path(os.environ.get("DATASET_E1", r"C:\Users\wilme\dev\structai\scripts\evaluacion\golden\e1_enrutador\dataset_e1.jsonl"))
NG, CALLEJONES = "normativa_general", {"vulnerabilidad_vivienda"}


def ruta(q: str) -> str:
    motores, _, _ = r._route_con_metodo(q)
    motores = plugins_chat.depurar_motores_extranjeros(q, motores, sgc_amenaza_sismica.detectar_municipio_en_texto)
    return motores[0] if motores else NG


def evaluar(casos):
    out = []
    for c in casos:
        d = ruta(c["pregunta"])
        out.append({"id": c["id"], "obtenido": d, "estricto": int(d == c["esperado"]), "aceptable": int(d in c["aceptables"]),
                    "callejon_falso": int(d in CALLEJONES and c["esperado"] not in CALLEJONES)})
    return out


def rss_mb() -> float:
    import psutil
    return psutil.Process().memory_info().rss / 1e6


if __name__ == "__main__":
    casos = [json.loads(x) for x in DATASET.read_text(encoding="utf-8").splitlines() if x.strip()]
    tuberia.calentar_enrutador()
    ram_minilm = rss_mb()
    prod = evaluar(casos)
    from sentence_transformers import SentenceTransformer
    e5 = SentenceTransformer("intfloat/multilingual-e5-small")
    ram_dos = rss_mb()

    def embed_e5(text: str) -> list[float]:
        return e5.encode("query: " + text, normalize_embeddings=True).tolist()
    r.embed_query = embed_e5
    importlib.reload(mrc)  # vuelve a tomar embed_query (e5) y recalcula los vectores de sus ejemplos
    assert mrc.embed_query is embed_e5
    todo = evaluar(casos)
    res = {"n": len(casos)}
    for nombre, f in (("produccion_minilm", prod), ("c_todo_e5", todo)):
        res[nombre] = {m: sum(x[m] for x in f) for m in ("estricto", "aceptable", "callejon_falso")}
    res["mcnemar_aceptable"] = mcnemar_exacto([x["aceptable"] for x in prod], [x["aceptable"] for x in todo])
    res["mcnemar_estricto"] = mcnemar_exacto([x["estricto"] for x in prod], [x["estricto"] for x in todo])
    perdidas = res["produccion_minilm"]["aceptable"] - res["c_todo_e5"]["aceptable"]
    res["c_todo_admisible"] = bool(perdidas <= 2 and res["c_todo_e5"]["callejon_falso"] <= res["produccion_minilm"]["callejon_falso"])
    res["ram_mb"] = {"proceso_con_minilm": round(ram_minilm), "con_minilm_y_e5": round(ram_dos), "extra_e5": round(ram_dos - ram_minilm)}
    res["cambios"] = [{"id": a["id"], "minilm": a["obtenido"], "e5": b["obtenido"]} for a, b in zip(prod, todo) if a["obtenido"] != b["obtenido"]]
    (SALIDA / "enrutamiento_c.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "cambios"}, ensure_ascii=False, indent=1, default=float))
