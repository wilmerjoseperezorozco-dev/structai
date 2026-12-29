"""Sortea el conjunto T de #352: 120 fragmentos de motor_chunks y ntc_chunks con más de 600 caracteres y cola de al menos 100 (enmienda 2), estratificados
por motor (ntc es un estrato), asignación proporcional con restos mayores, semilla 20261128.

Escribe la lista de ids (versionada) y, en _privado, la cola de cada fragmento (texto desde el carácter 600) para
escribir las preguntas leyendo SOLO la cola."""
from __future__ import annotations

import json
import random
from collections import defaultdict

from comun import COLA_MIN, CORTE, N_T, PRIVADO, SALIDA, SEMILLA, cargar_indice
from indice_local import CORPUS

idx = cargar_indice()
c_motor, c_ntc = CORPUS.index("motor"), CORPUS.index("ntc")
estratos: dict[str, list[int]] = defaultdict(list)
for i in range(idx.n):
    txt = idx.contenidos[i] or ""
    if len(txt) <= CORTE or len(txt[CORTE:].strip()) < COLA_MIN:
        continue
    if idx.corpus[i] == c_motor:
        estratos[idx.motores[i] or "(sin motor)"].append(i)
    elif idx.corpus[i] == c_ntc:
        estratos["ntc"].append(i)
total = sum(len(v) for v in estratos.values())
cuota = {k: N_T * len(v) / total for k, v in estratos.items()}
asig = {k: int(q) for k, q in cuota.items()}
for k in sorted(cuota, key=lambda k: (-(cuota[k] - asig[k]), k))[: N_T - sum(asig.values())]:
    asig[k] += 1
rng = random.Random(SEMILLA)
elegidos = []
for k in sorted(estratos):
    pool = sorted(estratos[k], key=lambda i: idx.ids[i])
    for i in rng.sample(pool, asig[k]):
        elegidos.append({"estrato": k, "fila": int(i), "chunk_id": idx.ids[i], "corpus": CORPUS[idx.corpus[i]],
                         "largo": len(idx.contenidos[i])})
SALIDA.mkdir(parents=True, exist_ok=True)
(SALIDA / "t_sorteo.json").write_text(json.dumps({"semilla": SEMILLA, "largos_por_estrato": {k: len(v) for k, v in sorted(estratos.items())},
                                                  "asignacion": dict(sorted(asig.items())), "elegidos": elegidos},
                                                 ensure_ascii=False, indent=1), encoding="utf-8")
PRIVADO.mkdir(parents=True, exist_ok=True)

with open(PRIVADO / "t_colas.jsonl", "w", encoding="utf-8") as f:
    for k, e in enumerate(elegidos):
        i = e["fila"]
        f.write(json.dumps({"n": k, **e, "cola": idx.contenidos[i][CORTE:]}, ensure_ascii=False) + "\n")
print(total, "largos;", dict(sorted(asig.items())))
