"""Sortea artículos de la NSR-10 con algún valor numérico, por título, sin los ya usados en otros bancos.

    python sortear.py TEXTO_NSR10 > sorteo.json     (texto extraído del PDF oficial; no se publica)"""
import json
import random
import re
import sys
from pathlib import Path

CUPO = {"A": 6, "B": 5, "C": 10, "D": 4, "E": 4, "F": 3, "G": 2, "H": 3, "I": 1, "J": 1, "K": 1}
RESERVA = 4            # candidatos por cupo: se toma en orden el primero que admita una pregunta con respuesta única
SEMILLA = 20261224
RAIZ = Path(__file__).resolve().parents[1]
USADOS = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in
                   [RAIZ / "dataset_baseline_nsr10.py", *(RAIZ / "busqueda_1535").glob("*.json"),
                    *(RAIZ / "simbolos_1531").glob("*.json"), *(RAIZ / "reparto_1540").glob("*.json")])
VALOR = re.compile(r"\d+(?:[.,]\d+)?\s*(?:mm|m\b|MPa|kPa|kN|%|cm|m²|horas|años|días|°)|\b0\.\d+|\b1\.\d+")


def main() -> None:
    texto = Path(sys.argv[1]).read_text(encoding="utf-8", errors="ignore")
    m = list(re.finditer(r"^\s*([A-K](?:\.\d+){2,5})\s*(?:--|—|–)\s", texto, re.MULTILINE))
    cuerpo = {}
    for a, b in zip(m, m[1:] + [None]):
        t = re.sub(r"\s+", " ", texto[a.end():b.start() if b else a.end() + 900]).strip()
        if 60 <= len(t) <= 900 and VALOR.search(t):
            cuerpo.setdefault(a.group(1), t)
    azar, salida = random.Random(SEMILLA), {}
    for titulo, n in CUPO.items():
        libres = sorted(k for k in cuerpo if k[0] == titulo and not re.search(re.escape(k) + r"(?!\d|\.\d)", USADOS))
        salida[titulo] = {"disponibles": len(libres), "sorteados": azar.sample(libres, min(n * RESERVA, len(libres)))}
    json.dump({"semilla": SEMILLA, "titulos": salida}, sys.stdout, ensure_ascii=False, indent=1)
    if len(sys.argv) > 2:
        for k in (k for v in salida.values() for k in v["sorteados"]):
            print(f"{k} | {cuerpo[k]}", file=sys.stderr)


if __name__ == "__main__":
    main()
