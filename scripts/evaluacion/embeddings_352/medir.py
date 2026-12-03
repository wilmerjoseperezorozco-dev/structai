"""Corre T y N con la tubería de producción para una o varias opciones de #352 y guarda los resultados por caso.

    python -I medir.py V A B      (C requiere el modelo e5-small en la caché local)

T: /consultar por defecto (ask_delegado, top_k = 10); acierto = el fragmento objetivo (o una pieza suya en A) entre
   los 4 primeros que llegan al contexto. También solo densa, con el filtro del corpus y motor del objetivo: R@4, R@20.
N: igual que las baterías: motores con ask_delegado(top_k=4) y NSR-10 con ask() por defecto; acierto = alguna variante
   del hecho en el texto de los 4 primeros fragmentos (`_contiene_alguna` de cada archivo de prueba)."""
from __future__ import annotations

import ast
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tuberia  # noqa: E402  (primero: corta la red y prepara el entorno)
from comun import RAIZ, SALIDA, cargar_indice  # noqa: E402
from indice_local import CORPUS  # noqa: E402
from opciones import OPCIONES  # noqa: E402

TESTS = RAIZ / "apps" / "api" / "tests"


def _casos_y_verificador(archivo: str, funcion_test: str):
    """Lee los casos de un archivo de prueba con ast (sin importarlo: importarlo cargaría el .env real)."""
    arbol = ast.parse((TESTS / archivo).read_text(encoding="utf-8"))
    listas, nodos_verif = {}, []
    for nodo in arbol.body:
        if isinstance(nodo, ast.Assign) and len(nodo.targets) == 1 and isinstance(nodo.targets[0], ast.Name):
            nombre = nodo.targets[0].id
            if nombre.startswith("CASOS_") and isinstance(nodo.value, ast.List):
                listas[nombre] = [[ast.literal_eval(a) for a in p.args] for p in nodo.value.elts]
            elif nombre.startswith("_"):
                nodos_verif.append(nodo)
        elif isinstance(nodo, ast.FunctionDef) and nodo.name == "_contiene_alguna":
            nodos_verif.append(nodo)
        elif isinstance(nodo, ast.FunctionDef) and nodo.name == funcion_test:
            dec = next(d for d in nodo.decorator_list if isinstance(d, ast.Call) and getattr(d.func, "attr", "") == "parametrize")
            usados = [n.id for n in ast.walk(dec.args[1]) if isinstance(n, ast.Name)]
    casos = [c for n in usados for c in listas[n]]
    entorno: dict = {}
    exec(compile(ast.Module(body=[ast.parse("import re").body[0], *nodos_verif], type_ignores=[]), archivo, "exec"), entorno)
    return casos, entorno["_contiene_alguna"]


def correr(opcion: str) -> dict:
    t0 = time.perf_counter()
    base = cargar_indice()
    idx, embed = OPCIONES[opcion](base)
    t_prep = time.perf_counter() - t0
    tuberia.usar(idx, embed)
    T = [json.loads(x) for x in (SALIDA / "t.jsonl").read_text(encoding="utf-8").splitlines()]
    raiz_id = (lambda cid: cid.split("::p")[0]) if opcion == "A" else (lambda cid: cid)
    res_t, lat = [], []
    for c in T:
        chunks, info = tuberia.recuperar(c["pregunta"])
        top = [raiz_id(x.chunk_id) for x in chunks]
        t1 = time.perf_counter()
        q = np.asarray(embed(c["pregunta"]), dtype=np.float32)
        lat.append(time.perf_counter() - t1)
        mascara = idx._filtro((CORPUS.index("motor" if c["estrato"] != "ntc" else "ntc"),), None,
                              None if c["estrato"] == "ntc" else c["estrato"])
        densa = [raiz_id(idx.ids[i]) for i in idx._semantica(q, mascara, 400)]
        densa_unica = list(dict.fromkeys(densa))
        res_t.append({"n": c["n"], "acierto4": c["chunk_id"] in top[:4], "rango": top.index(c["chunk_id"]) + 1 if c["chunk_id"] in top else None,
                      "densa_r4": c["chunk_id"] in densa_unica[:4], "densa_r20": c["chunk_id"] in densa_unica[:20], **info})
    res_n = []
    for archivo, funcion, delegado in (("test_rag_motores_regresion.py", "test_delegador_enruta_y_responde_hecho_verificado", True),
                                       ("test_rag_nsr10_regresion.py", "test_respuesta_contiene_hecho_verificado", False)):
        casos, contiene = _casos_y_verificador(archivo, funcion)
        for caso in casos:
            pregunta, variantes = (caso[1], caso[2]) if delegado else (caso[0], caso[1])
            chunks, info = tuberia.recuperar(pregunta, top_k=4, delegado=True) if delegado else tuberia.recuperar(pregunta, delegado=False)
            texto = "\n".join(x.contenido or "" for x in chunks[:4])
            res_n.append({"archivo": archivo, "pregunta": pregunta, "acierto": bool(contiene(texto, variantes)), **info})
    return {"opcion": opcion, "segundos_preparacion": round(t_prep, 1), "filas_indice": idx.n,
            "latencia_vector_consulta_s": {"p50": float(np.median(lat)), "p95": float(np.percentile(lat, 95))},
            "t": res_t, "n": res_n}


if __name__ == "__main__":
    print("enrutador:", tuberia.calentar_enrutador(), flush=True)
    for op in sys.argv[1:]:
        r = correr(op)
        (SALIDA / f"resultado_{op}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        print(op, "T R@4 =", sum(x["acierto4"] for x in r["t"]), "/", len(r["t"]),
              "| N =", sum(x["acierto"] for x in r["n"]), "/", len(r["n"]), "| prep", r["segundos_preparacion"], "s", flush=True)
