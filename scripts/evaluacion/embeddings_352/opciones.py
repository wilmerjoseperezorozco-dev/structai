"""Las cuatro opciones de #352 sobre la misma instantánea del índice.

V  actual: vectores de la instantánea (MiniLM, truncados a 128 tokens).
A  re-troceo: cada fragmento de más de 600 caracteres se reemplaza por piezas de ≤ 500 con 100 de solapamiento, en la
   parte densa Y en la léxica (son filas nuevas). Mismo modelo.
B  ventanas: cada fragmento de más de 500 caracteres tiene un vector por ventana de ≤ 500 (100 de solapamiento); la
   distancia densa del fragmento es la mínima de sus ventanas. La parte léxica no cambia. Mismo modelo.
C  multilingual-e5-small: todos los vectores se recalculan con "passage: " y la consulta con "query: ". La parte léxica
   no cambia. El enrutador sigue con MiniLM (variante C-búsqueda de la enmienda 1).

Los vectores calculados se guardan en _privado (no se versionan) para no recalcular."""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from comun import CORTE, PRIVADO
from indice_local import CORPUS, IndiceLocal, construir_archivo

LARGO, SOLAPE = 500, 100
MODELO_E5 = "intfloat/multilingual-e5-small"


def ventanas(txt: str) -> list[str]:
    inicios = [0]
    while inicios[-1] + LARGO < len(txt):
        inicios.append(inicios[-1] + LARGO - SOLAPE)
    return [txt[s:s + LARGO] for s in inicios]


def _codificar(modelo, textos: list[str], ruta: Path, lote: int = 64) -> np.ndarray:
    if ruta.exists():
        z = np.load(ruta)
        if int(z["n"]) == len(textos):
            return z["v"]
    t0 = time.perf_counter()
    v = modelo.encode(textos, batch_size=lote, normalize_embeddings=True, show_progress_bar=False,
                      convert_to_numpy=True).astype(np.float32)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    np.savez(ruta, v=v, n=len(textos), segundos=time.perf_counter() - t0)
    return v


def _minilm():
    import rag_multi_norma as rag
    return rag._embedding_model()


def opcion_v(base: IndiceLocal):
    import rag_multi_norma as rag
    return base, rag.embed_query


def opcion_a(base: IndiceLocal):
    import rag_multi_norma as rag
    ruta = PRIVADO / "indice_A.npz"
    if not ruta.exists():
        largos = [i for i in range(base.n) if len(base.contenidos[i] or "") > CORTE]
        piezas = [(i, k, p) for i in largos for k, p in enumerate(ventanas(base.contenidos[i]))]
        vec = _codificar(_minilm(), [p for _, _, p in piezas], PRIVADO / "vec_A_piezas.npz")
        por_fila: dict[int, list] = {}
        for (i, k, p), v in zip(piezas, vec):
            por_fila.setdefault(i, []).append((k, p, v))
        filas = []
        for i in range(base.n):
            comun = dict(corpus=CORPUS[base.corpus[i]], norma=base.normas[i], seccion=base.secciones[i],
                         motor=base.motores[i], norma_id=base.norma_ids[i])
            if i in por_fila:
                for k, p, v in por_fila[i]:
                    filas.append({**comun, "id": f"{base.ids[i]}::p{k}", "contenido": p, "embedding": v.tolist()})
            else:
                filas.append({**comun, "id": base.ids[i], "contenido": base.contenidos[i],
                              "embedding": base.emb[i].tolist() if base.tiene_emb[i] else None})
        construir_archivo(filas, base.normas_registro, ruta, {"opcion": "A #352"})
    return IndiceLocal.cargar(ruta), rag.embed_query


class IndiceVentanas(IndiceLocal):
    """Parte densa por ventanas: distancia del fragmento = mínima de sus vectores."""

    def poner_ventanas(self, vectores: np.ndarray, dueno: np.ndarray):
        self.v_ventanas, self.v_dueno = vectores, dueno

    def _semantica(self, q, mascara, limite):
        qn = np.asarray(q, dtype=np.float32)
        qn = qn / (np.linalg.norm(qn) or 1.0)
        dist_v = 1.0 - (self.v_ventanas @ qn) / np.maximum(np.linalg.norm(self.v_ventanas, axis=1), 1e-30)
        dist = np.full(self.n, np.inf, dtype=np.float64)
        np.minimum.at(dist, self.v_dueno, dist_v)
        cand = np.flatnonzero(mascara & np.isfinite(dist))
        if cand.size == 0:
            return []
        orden = np.argsort(dist[cand], kind="stable")[:limite]
        return cand[orden].tolist()


def opcion_b(base: IndiceLocal):
    import rag_multi_norma as rag
    largos = [i for i in range(base.n) if len(base.contenidos[i] or "") > LARGO]
    piezas = [(i, p) for i in largos for p in ventanas(base.contenidos[i])]
    vec = _codificar(_minilm(), [p for _, p in piezas], PRIVADO / "vec_B_ventanas.npz")
    set_largos = set(largos)
    cortos = [i for i in range(base.n) if i not in set_largos and base.tiene_emb[i]]
    vectores = np.vstack([base.emb[cortos], vec]).astype(np.float32)
    dueno = np.array(cortos + [i for i, _ in piezas], dtype=np.int64)
    idx = IndiceVentanas(base.corpus, base.ids, base.normas, base.secciones, base.contenidos, base.motores,
                         base.norma_ids, base.emb, base.tiene_emb, [], np.zeros(1, dtype=np.int64),
                         base.post_doc, base.post_n, base.normas_registro, base.manifiesto)
    idx.vocab, idx.post_ptr = base.vocab, base.post_ptr
    idx.poner_ventanas(vectores, dueno)
    return idx, rag.embed_query


def opcion_c(base: IndiceLocal):
    import os
    os.environ["HF_HUB_OFFLINE"] = "1"
    from sentence_transformers import SentenceTransformer
    modelo = SentenceTransformer(MODELO_E5)
    textos = ["passage: " + (base.contenidos[i] or "") for i in range(base.n)]
    vec = _codificar(modelo, textos, PRIVADO / "vec_C_e5.npz", lote=32)
    idx = IndiceLocal(base.corpus, base.ids, base.normas, base.secciones, base.contenidos, base.motores,
                      base.norma_ids, vec, base.tiene_emb.copy() | True, [], np.zeros(1, dtype=np.int64),
                      base.post_doc, base.post_n, base.normas_registro, base.manifiesto)
    idx.vocab, idx.post_ptr = base.vocab, base.post_ptr

    def embed(text: str) -> list[float]:
        return modelo.encode("query: " + text, normalize_embeddings=True).tolist()
    return idx, embed


OPCIONES = {"V": opcion_v, "A": opcion_a, "B": opcion_b, "C": opcion_c}
