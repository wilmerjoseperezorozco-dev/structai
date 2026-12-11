"""Equivalencia del sandbox Docker frente al sandbox local original (desviación del preregistro, 2026-12-10).

Vuelve a ejecutar, dentro del contenedor, cada celda de `ejecutar_python` ya registrada en las corridas y compara la
salida recortada con la que vio el modelo. No lee respuestas esperadas ni calcula resultados por brazo.

Uso:
  python verificar_equivalencia_sandbox.py <corridas.jsonl> [--informe salida.json]
Sale con código 1 si alguna celda difiere por algo distinto de la ruta del archivo temporal en un traceback.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arnes  # noqa: E402

RUTA_TEMPORAL = re.compile(r'File "[^"]*celda\.py"|File "<stdin>"')


def normalizar(texto: str) -> str:
    """La única diferencia admitida: el nombre del archivo en un traceback (temporal aleatorio frente a <stdin>)."""
    return RUTA_TEMPORAL.sub('File "<celda>"', texto)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("corridas")
    ap.add_argument("--informe")
    a = ap.parse_args()
    arnes.verificar_sandbox()
    celdas = []
    for linea in Path(a.corridas).read_text(encoding="utf-8").splitlines():
        if linea.strip():
            celdas += [h for h in json.loads(linea)["herramientas"] if h["nombre"] == "ejecutar_python"]
    iguales = solo_ruta = 0
    distintas = []
    for i, h in enumerate(celdas):
        salida = arnes.correr_herramienta("B", "ejecutar_python", h["argumentos"])
        nueva = salida[:arnes.RECORTE] + ("…[recortado]" if len(salida) > arnes.RECORTE else "")
        if nueva == h["resultado"]:
            iguales += 1
        elif normalizar(nueva) == normalizar(h["resultado"]):
            solo_ruta += 1
        else:
            distintas.append({"celda": i, "antes": h["resultado"][:400], "ahora": nueva[:400]})
    informe = {"celdas": len(celdas), "identicas_byte_a_byte": iguales, "difieren_solo_en_ruta_del_traceback": solo_ruta,
               "distintas": len(distintas), "detalle_distintas": distintas}
    print(json.dumps({k: v for k, v in informe.items() if k != "detalle_distintas"}, ensure_ascii=False))
    for d in distintas[:10]:
        print(json.dumps(d, ensure_ascii=False))
    if a.informe:
        Path(a.informe).write_text(json.dumps(informe, ensure_ascii=False, indent=1), encoding="utf-8")
    sys.exit(1 if distintas else 0)


if __name__ == "__main__":
    main()
