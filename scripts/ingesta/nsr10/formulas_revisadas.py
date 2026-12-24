"""Escribe packages/structai/formulas_nsr10.json con las fórmulas del Título C (#1544).

formulas_pdf.py las lee de la geometría del PDF; todas se compararon con el recorte de la página oficial. Las que el programa
no resuelve bien se quitan aquí (QUITAR) y se escriben a mano mirando la página (A_MANO).

Uso: python formulas_revisadas.py salida_de_formulas_pdf.json"""
import json
import re
import sys
from pathlib import Path

DESTINO = Path(__file__).resolve().parents[3] / "packages" / "structai" / "formulas_nsr10.json"
QUITAR = {
    "C.10.10.6.1": ("0.2E",),                 # la página imprime «El» por «E» en Ec·Ig
    "C.12.2.3": ("(cb + Ktr/db)",),           # impresa en línea sin paréntesis; la ecuación completa ya la trae bien
    "C.13.6.4.2": ("(x/y)",), "C.14.8.3": ("1 − ",), "C.18.6.2.1": ("Ppx = Ppj·e",), "C-A.3.3.1": ("∑",), "C-D.5.2.2": ("Nb = 3.9",),
    "C-G.4.6": ("k=", "k ="),
}
A_MANO = {
    "B.6.5.11.1.1": ["Ri = 1.0, o bien Ri = 0.5·(1 + 1/√(1 + Vi/(11000·Aog))) ≤ 1.0 (B.6.5-14)"],
    "C.10.10.6.1": ["EI = (0.2·Ec·Ig + Es·Ise)/(1 + βdns)"],
    "C.11.4.6.3": ["Av,mín = 0.062·√f'c·bw·s/fyt ≥ 0.35·bw·s/fyt (C.11-13)"],
    "C.13.6.4.2": ["C = Σ(1 − 0.63·x/y)·(x³·y/3) (C.13-6)"],
    "C.14.8.3": ["Mu = Mua/(1 − 5·Pu·ℓc²/(0.75·48·Ec·Icr)) (C.14-6)"],
    "C.18.6.2.1": ["Ppx = Ppj·e^(−(K·ℓpx + μp·αpx)) (C.18-1)"],
    "C-A.3.3.1": ["Σ(Asi/(bs·si))·sen αi ≥ 0.003"],
    "C-D.5.2.2": ["Nb = 3.9·λ·√f'c·hef^(5/3) (C-D-8)"],
    "C-G.4.6": ["k = √((n·ρ)² + 2·n·ρ) − n·ρ", "k = √(n²·(ρ + ρ')² + 2·n·(ρ + ρ'·d'/d)) − n·(ρ + ρ')"],
    "F.4.2.1.1.2": ["wf = √(0.061·t·d·E/fav)·⁴√(100·cf/d) (F.4.2.1-1)"],
}


def pulir(t: str) -> str:
    """«Mcr = ((fr·Ig)/yt)» se lee mejor «Mcr = (fr·Ig)/yt»; y la inercia impresa como ele después de una cifra."""
    t = re.sub(r"(?<=\d)lg\b", "Ig", t).replace("·ó·", " ó ")
    m = re.match(r"(.*?= )\((.*)\)$", t)
    if m:
        prof = 0
        for c in m.group(2):
            prof += (c == "(") - (c == ")")
            if prof < 0:
                return t
        return m.group(1) + m.group(2)
    return t


def revisar(leidas: dict[str, list[dict]]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for num, fs in leidas.items():
        malas = QUITAR.get(num, ())
        buenas = [pulir(f["texto"]) for f in fs if not f["texto"].startswith(malas) and not any(f"= ({m}" in f["texto"] for m in malas)
                  and not (num == "C.10.10.6.1" and "0.2E" in f["texto"])]
        if buenas:
            out[num] = buenas
    for num, fs in A_MANO.items():
        out[num] = out.get(num, []) + fs
    return dict(sorted(out.items()))


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        d = revisar(json.load(f))
    with open(DESTINO, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, indent=0)
        f.write("\n")
    print(len(d), "artículos,", sum(map(len, d.values())), "fórmulas")
