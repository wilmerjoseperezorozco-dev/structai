"""Fusiona los 103 casos promovidos (ver revisar_manual_qlora.py) con el
train/heldout ya generado por exportar_dataset_qlora.py -- mismo split
85/15, misma semilla, para que el resultado siga siendo reproducible.

Ejecutarlo dos veces no cambia nada (#873): un promovido que ya está en train o en heldout no se vuelve a agregar, y si la
misma pregunta queda en los dos archivos se detiene sin escribir."""
import json
import random
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = PROJECT_ROOT / "scripts" / "evaluacion" / "qlora_export"

SEED_SPLIT = 42
FRACCION_HELDOUT = 0.15


def leer_jsonl(ruta: Path) -> list[dict]:
    with open(ruta, encoding="utf-8") as f:
        return [json.loads(l) for l in f]


def escribir_jsonl(ruta: Path, filas: list[dict]) -> None:
    with open(ruta, "w", encoding="utf-8") as f:
        for fila in filas:
            f.write(json.dumps(fila, ensure_ascii=False) + "\n")


def pregunta(fila: dict) -> str:
    """Lo que identifica un ejemplo: el último mensaje del usuario, sin diferencias de espacios ni mayúsculas."""
    return " ".join([m["content"] for m in fila["messages"] if m["role"] == "user"][-1].split()).casefold()


def fusionar(train: list[dict], heldout: list[dict], promovidos: list[dict]) -> tuple[list[dict], list[dict]]:
    """Reparte los promovidos 85/15 (la partición depende solo de la semilla) y agrega los que falten."""
    baraja = promovidos[:]
    random.Random(SEED_SPLIT).shuffle(baraja)
    n = max(1, round(len(baraja) * FRACCION_HELDOUT)) if baraja else 0
    vistas = {pregunta(f) for f in train + heldout}
    salida = []
    for base, nuevos in ((train, baraja[n:]), (heldout, baraja[:n])):
        lista = list(base)
        for f in nuevos:
            if pregunta(f) not in vistas:
                vistas.add(pregunta(f))
                lista.append(f)
        salida.append(lista)
    claves = [[pregunta(f) for f in lista] for lista in salida]
    if len(set(claves[0] + claves[1])) != len(claves[0]) + len(claves[1]):
        raise ValueError("hay preguntas repetidas dentro de train o heldout, o entre los dos: no se escribe nada")
    return salida[0], salida[1]


def main() -> None:
    train = leer_jsonl(OUT_DIR / "train.jsonl")
    heldout = leer_jsonl(OUT_DIR / "heldout.jsonl")
    promovidos = leer_jsonl(OUT_DIR / "revisar_manual_promovidos.jsonl")

    train_final, heldout_final = fusionar(train, heldout, promovidos)

    escribir_jsonl(OUT_DIR / "train.jsonl", train_final)
    escribir_jsonl(OUT_DIR / "heldout.jsonl", heldout_final)

    print(f"train.jsonl: {len(train)} -> {len(train_final)} (+{len(train_final) - len(train)} promovidos)")
    print(f"heldout.jsonl: {len(heldout)} -> {len(heldout_final)} (+{len(heldout_final) - len(heldout)} promovidos)")
    print(f"heldout: {len(heldout_final) / (len(train_final) + len(heldout_final)):.1%} del total")
    print(f"\nTotal dataset verificado final: {len(train_final) + len(heldout_final)} pares")


if __name__ == "__main__":
    main()
