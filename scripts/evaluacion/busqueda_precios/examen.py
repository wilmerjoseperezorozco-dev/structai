"""Examen de la búsqueda de precios. Ver README.md."""
import json
import random
import re
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(RAIZ / "packages" / "structai"), str(RAIZ / "packages" / "contrato-motor")]

MANUAL = [
    ("¿Cuánto cuesta el concreto corriente de 3000 psi por m³ en Barranquilla?", r"^concreto (corriente|cte).*3000"),
    ("¿Cuánto cuesta la repisa de madera ordinaria para formaleta?", r"^repisa"),
    ("¿Qué precio tiene la malla electrosoldada XX-159?", r"malla electrosoldada xx-?159"),
    ("¿Precio del cemento gris por kilo?", r"^cemento gris"),
    ("¿A cómo está el bulto de cemento gris?", r"cemento gris"),
    ("Necesito el valor de la varilla de 1/2 pulgada", r"(barra|varilla|hierro|acero corr).*1/2"),
    ("¿Cuánto vale la arena de peña el metro cúbico?", r"arena.*pena"),
    ("precio de la puntilla con cabeza de 2 pulgadas", r"puntilla con cabeza 2"),
    ("¿Cuánto me cuesta el alquiler de una retroexcavadora?", r"retroexcavadora"),
    ("¿Cuánto cobra un oficial de albañilería?", r"oficial albanileria"),
    ("precio de un inodoro instalado", r"inodoro"),
    ("¿Cuánto cuesta pañetar un muro?", r"panete"),
    ("valor del revoque de muros por metro cuadrado", r"panete|revoque|friso"),
    ("¿Qué vale el lavamanos?", r"lavamanos"),
    ("¿Cuánto cuesta el estuco y vinilo a tres manos?", r"estuco y vinilo"),
    ("precio del bloque de concreto de 10x20x40", r"bloque.*10x20x40"),
    ("¿Cuánto cuesta un breaker monopolar de 20 amperios?", r"breaker.*monop"),
    ("¿Cuánto cuesta el tubo conduit PVC de 3/4?", r"conduit.*3/4"),
    ("costo de demoler un andén de concreto", r"demol.*anden|anden.*demol"),
    ("¿Cuánto cuesta construir un andén de concreto?", r"anden.*concreto"),
    ("precio de la lámina de yeso resistente a la humedad", r"yeso resistente.*humedad"),
    ("¿Cuánto vale la membrana curadora?", r"membrana curadora"),
    ("¿Cuánto cuesta el alambre negro para amarrar?", r"alambre negro"),
    ("precio de una losa maciza", r"losa maciza|placa maciza"),
    ("¿Cuánto gana un maestro de obra?", r"^maestro"),
    ("valor de la excavación manual por metro cúbico", r"excavacion.*manual|manual.*excavacion"),
]
PLANTILLAS = ("¿Cuánto cuesta {} en Barranquilla?", "precio de {}", "¿Qué valor tiene {} actualmente?", "Necesito saber cuánto vale {} para un presupuesto")
CORRUPTA = re.compile(r"(\d[\d.,]*\s+){3}")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return re.sub(r"\s+", " ", "".join(c for c in s if not unicodedata.combining(c))).strip()


def preguntas(carpeta: str) -> list[tuple[str, str, str]]:
    import polars as pl
    q = pl.read_parquet(f"{carpeta}/apu_insumos_referencia.parquet").filter((pl.col("tipo_fuente") == "catalogo_structai") & (pl.col("precio_unitario_real") > 0))
    a = pl.read_parquet(f"{carpeta}/apu_precios_referencia.parquet").filter((pl.col("tipo_fuente") != "catalogo_iad_mipymes") & (pl.col("precio_todo_costo") > 0))
    n = pl.read_parquet(f"{carpeta}/apu_items_nacional.parquet")
    rng, salida = random.Random(1599), [("M", p, r) for p, r in MANUAL]
    for grupo, nombres, k, largo in (("I", q["insumo"], 40, 45), ("A", a["actividad"], 30, 70), ("N", n["item_nombre"], 30, 70)):
        limpios = sorted({x for x in nombres.drop_nulls().to_list() if 6 <= len(x) <= largo and not CORRUPTA.search(x) and "%" not in x})
        for i, x in enumerate(rng.sample(limpios, k)):
            salida.append((grupo, PLANTILLAS[i % 4].format(x.lower()), "^" + re.escape(norm(x))))
    return salida


def main():
    import httpx
    import rag_multi_norma as rag
    todas = preguntas(sys.argv[1])
    mitad = {"pares": todas[::2], "impares": todas[1::2], "todas": todas}[sys.argv[2]]

    def uno(caso):
        grupo, pregunta, patron = caso
        for intento in range(3):                    # el servidor corta a veces la conexión compartida
            try:
                nombres = [norm(p.nombre) for p in rag.buscar_precios_apu(pregunta, top_k=8)]
                break
            except httpx.TransportError:
                if intento == 2:
                    raise
        return grupo, pregunta, next((i for i, n in enumerate(nombres, 1) if re.search(patron, n)), 0), nombres[:3]

    with ThreadPoolExecutor(3) as ex:
        filas = list(ex.map(uno, mitad))
    for g in "MIAN":
        r = [f[2] for f in filas if f[0] == g]
        print(g, "n", len(r), "en 8:", sum(x > 0 for x in r), "en 3:", sum(0 < x <= 3 for x in r))
    if "-v" in sys.argv:
        for f in filas:
            if not f[2]:
                print(json.dumps(f, ensure_ascii=False)[:330])


if __name__ == "__main__":
    main()
