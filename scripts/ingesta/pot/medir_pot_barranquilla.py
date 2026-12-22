"""Efecto de agregar el POT de Barranquilla al índice, medido en local antes de escribir en la base.

    python scripts/ingesta/pot/medir_pot_barranquilla.py      (requiere apps/api/datos_indice/indice_rag.npz y 'extraer')

Criterios fijados antes de correr (2026-12-22):
  A. Preguntas del POT: el artículo esperado está entre los 10 primeros en >= 80 % (búsqueda global y con motor geopot).
  B. Preguntas ajenas (baseline de 278): <= 5 % recibe algún fragmento del POT entre los 10 primeros.
Primera corrida, sin alcance territorial: A 17/20 y 18/20; B 22/278 (7,9 %), NO CUMPLE. Por eso existe
alcance_territorial.py. Con él, una pregunta que no nombra a Barranquilla ni al decreto da el mismo resultado que antes
(lo prueba apps/api/tests/test_alcance_territorial.py), así que en B solo hace falta buscar las que sí lo nombran.
Las preguntas del POT las escribió Claude mirando los epígrafes, no los resultados: es una prueba de cordura, no una
estimación de la calidad con usuarios reales.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packages" / "construdata"))
from alcance_territorial import normas_fuera_de_alcance  # noqa: E402
from indice_local import CORPUS, IndiceLocal, construir_archivo  # noqa: E402

PREGUNTAS = [
    ("¿Qué usos se permiten en el antejardín en Barranquilla?", {514, 513, 515, 650}),
    ("¿Cómo se define la dimensión de los antejardines según el POT de Barranquilla?", {511, 512}),
    ("¿Qué condiciones tienen los voladizos en Barranquilla?", {537, 656}),
    ("¿Se puede ocupar el antejardín con un sótano en Barranquilla?", {531}),
    ("¿Cómo se cuentan los pisos o la altura de un edificio en el POT de Barranquilla?", {553, 554}),
    ("¿Un mezzanine cuenta como piso según el POT de Barranquilla?", {554, 553}),
    ("¿Cuántos parqueaderos exige el POT de Barranquilla según el uso?", {518, 519, 520, 521, 522, 523, 524, 525}),
    ("¿Qué aislamientos debo dejar entre edificaciones del mismo predio en Barranquilla?", {549, 547, 548, 651}),
    ("¿Qué porcentaje de un parque puede ser zona dura en Barranquilla?", {280, 281}),
    ("¿Qué cesiones obligatorias hay en tratamiento de desarrollo en Barranquilla?", {356, 357, 358, 360, 276}),
    ("¿Cómo se entregan al Distrito las zonas de cesión gratuita?", {290, 291, 294}),
    ("¿A qué distancia de los linderos van los tanques de una estación de servicio en Barranquilla?", {604}),
    ("¿Qué altura máxima puede tener una antena de telefonía celular en Barranquilla?", {250}),
    ("¿Qué manejo tienen las rondas de los cauces y arroyos en el POT de Barranquilla?", {24, 60, 23, 25}),
    ("¿Cómo se manejan las zonas de riesgo bajo en Barranquilla?", {51}),
    ("¿Quién puede imponer una afectación a un inmueble en Barranquilla?", {460}),
    ("¿Se pueden sustituir zonas de uso público en Barranquilla?", {298, 297, 299}),
    ("¿Qué distancia de aislamiento ambiental exige un relleno sanitario en el POT de Barranquilla?", {666}),
    ("¿Desde cuándo rige el Decreto 0212 de 2014 y qué deroga?", {697}),
    ("¿Cómo se corrigen las imprecisiones cartográficas de los planos del POT de Barranquilla?", {692}),
]


def main() -> int:
    from sentence_transformers import SentenceTransformer
    base = IndiceLocal.cargar(ROOT / "apps" / "api" / "datos_indice" / "indice_rag.npz")
    pot = json.loads((ROOT / "packages/construdata/normativa_raw/pot/barranquilla/DECRETO-0212-2014.json").read_text(encoding="utf-8"))["chunks"]
    ajenas = sorted({json.loads(x)["user_input"] for x in (ROOT / "scripts/evaluacion/baseline_2026-09-09_278preguntas_muestras.jsonl")
                     .read_text(encoding="utf-8").splitlines() if x.strip()})
    modelo = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
    emb = modelo.encode([c["contenido"] for c in pot], normalize_embeddings=True, batch_size=64)
    filas = [{"corpus": CORPUS[int(base.corpus[i])], "id": base.ids[i], "norma": base.normas[i], "seccion": base.secciones[i],
              "contenido": base.contenidos[i], "motor": base.motores[i], "norma_id": base.norma_ids[i],
              "embedding": base.emb[i] if base.tiene_emb[i] else None} for i in range(len(base.ids))]
    filas += [{"corpus": "motor", "id": f"pot-{i}", "norma": "Decreto 0212 de 2014 (POT de Barranquilla)", "seccion": c["seccion"],
               "contenido": c["contenido"], "motor": "geopot", "norma_id": None, "embedding": e} for i, (c, e) in enumerate(zip(pot, emb))]
    with tempfile.TemporaryDirectory() as d:
        man = construir_archivo(filas, {}, Path(d) / "x.npz", {})
        nuevo = IndiceLocal.cargar(Path(d) / "x.npz")
        print(f"índice: {len(base.ids)} -> {len(filas)} filas, {man['bytes'] / 1e6:.1f} MB")
        ok = True
        q = modelo.encode([p for p, _ in PREGUNTAS], normalize_embeddings=True)
        for motor in (None, "geopot"):
            aciertos = []
            for (p, esperados), e in zip(PREGUNTAS, q):
                r = nuevo.search_knowledge(e, p, None, 10, p_motor=motor, excluir_normas=normas_fuera_de_alcance(p))
                hallados = [int(x.seccion.split()[1]) for x in r if x.chunk_id.startswith("pot-")]
                aciertos.append(bool(esperados & set(hallados)))
                if not aciertos[-1]:
                    print(f"   no: {p} -> {hallados or [x.norma for x in r][:4]}")
            ok &= np.mean(aciertos) >= 0.80
            print(f"A. motor={motor}: {sum(aciertos)}/{len(aciertos)}")
        en_juego = [p for p in ajenas if not normas_fuera_de_alcance(p)]
        q = modelo.encode(en_juego, normalize_embeddings=True, batch_size=64)
        con_pot = []
        for p, e in zip(en_juego, q):
            k = sum(x.chunk_id.startswith("pot-") for x in nuevo.search_knowledge(e, p, None, 10))
            if k:
                con_pot.append((k, p))
        ok &= len(con_pot) / len(ajenas) <= 0.05
        print(f"B. {len(con_pot)}/{len(ajenas)} ajenas reciben POT; {len(en_juego)} nombran a Barranquilla ({len(con_pot) / len(ajenas):.1%})")
        for k, p in sorted(con_pot, reverse=True)[:12]:
            print(f"   {k}: {p[:130]}")
    print("CUMPLE" if ok else "NO CUMPLE")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
