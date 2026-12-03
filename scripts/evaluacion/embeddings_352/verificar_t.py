"""Comprueba que cada hecho de T sea literal y esté DESPUÉS del carácter 600 de su fragmento, y escribe t.jsonl."""
from __future__ import annotations

import json

from comun import CORTE, SALIDA
from preguntas_t import PREGUNTAS

sorteo = json.loads((SALIDA / "t_sorteo.json").read_text(encoding="utf-8"))["elegidos"]
from comun import cargar_indice  # noqa: E402

idx = cargar_indice()
assert len(PREGUNTAS) == len(sorteo) and [p[0] for p in PREGUNTAS] == list(range(len(sorteo)))
malos = []
with open(SALIDA / "t.jsonl", "w", encoding="utf-8") as f:
    for (n, preg, hechos), e in zip(PREGUNTAS, sorteo):
        txt = idx.contenidos[e["fila"]]
        assert idx.ids[e["fila"]] == e["chunk_id"]
        cola, cabeza = txt[CORTE:].lower(), txt[:CORTE].lower()
        ok = [h for h in hechos if h.lower() in cola]
        if not ok:
            malos.append((n, hechos))
        solo_cola = all(h.lower() not in cabeza for h in ok)
        f.write(json.dumps({"n": n, "fila": e["fila"], "chunk_id": e["chunk_id"], "estrato": e["estrato"],
                            "pregunta": preg, "hechos": hechos, "hecho_tambien_en_cabeza": not solo_cola},
                           ensure_ascii=False) + "\n")
print("hechos no encontrados en la cola:", malos or "ninguno")
