"""S4 de #1531: ¿escribir el símbolo con la tecla empeora la búsqueda en la norma? Recorrido real del chat, sin modelo de lenguaje.

    python medir_busqueda.py medir palabras|tecla|simbolo salida.json   (los tres se pueden correr a la vez, unos 7 min cada uno)
    python medir_busqueda.py comparar palabras.json tecla.json

`medir` necesita el índice local (RAG_INDICE_LOCAL_RUTA) y las variables de Supabase y Groq con cualquier texto: no usa la red.
"""
import hashlib
import json
import random
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[2]
MARGEN = 0.05       # fijado en #1531 antes de medir
FORMAS = {"palabras": lambda m: m.nombre, "tecla": lambda m: f"{m.nombre} {m.simbolo}", "simbolo": lambda m: m.simbolo}


def huella(texto: str) -> str:
    return hashlib.sha256((texto or "").encode()).hexdigest()[:16]


def puesto(textos, correctos: set) -> int:
    """Puesto del primer fragmento correcto; 0 si no está."""
    return next((i for i, t in enumerate(textos, 1) if huella(t) in correctos), 0)


def comparar(base, nueva, k: int = 8, margen: float = MARGEN, muestras: int = 20000, semilla: int = 1531) -> dict:
    """Recall@k de cada forma y diferencia pareada. No inferior si el límite inferior unilateral del 95 % supera -margen."""
    a, b = dict(base), dict(nueva)
    if not a or a.keys() != b.keys():
        raise ValueError("las dos formas deben responder las mismas preguntas")
    acierto = lambda p: 0 < p <= k
    d = [acierto(b[i]) - acierto(a[i]) for i in sorted(a)]
    r = random.Random(semilla)
    medias = sorted(sum(r.choices(d, k=len(d))) / len(d) for _ in range(muestras))
    return {"n": len(d), "base": sum(map(acierto, a.values())) / len(d), "nueva": sum(map(acierto, b.values())) / len(d), "diferencia": sum(d) / len(d),
            "ic95": [medias[int(0.025 * muestras)], medias[int(0.975 * muestras) - 1]], "limite_unilateral": medias[int(0.05 * muestras)],
            "gana": d.count(1), "pierde": d.count(-1), "no_inferior": medias[int(0.05 * muestras)] > -margen}


def medir(forma: str) -> list:
    sys.path[:0] = [str(RAIZ / "packages" / "structai"), str(RAIZ / "packages" / "contrato-motor"), str(RAIZ / "apps" / "api")]
    import rag_multi_norma as rmn
    from contrato_motor.simbolos import diccionario
    mags, filas = diccionario(), []
    rmn._descomponer_pregunta = lambda q: [q]       # ese paso lo hace un modelo de lenguaje; todas estas preguntas son de un solo tema
    for p in json.loads((AQUI / "preguntas.json").read_text(encoding="utf-8"))["preguntas"]:
        q = re.sub(r"\{(\w+)\}", lambda x: FORMAS[forma](mags[x.group(1)]), p["plantilla"])
        _, candidatos = rmn._recuperar_candidatos_normativa(q, None, 24)
        top = rmn._rerank_chunks(q, rmn._fusionar_candidatos([candidatos], limite=60), 8)
        filas.append([p["id"], puesto([c.contenido for c in top], {c["huella"] for c in p["correctos"]})])
    return filas


if __name__ == "__main__":
    if sys.argv[1] == "medir":
        Path(sys.argv[3]).write_text(json.dumps(medir(sys.argv[2])), encoding="utf-8")
    else:
        print(json.dumps(comparar(*(json.loads(Path(f).read_text(encoding="utf-8")) for f in sys.argv[2:4])), indent=1))
