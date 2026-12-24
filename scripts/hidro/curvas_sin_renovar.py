"""EN25: edad de la curva nivel–caudal en una muestra de estaciones del IDEAM.

Preregistro: docs/investigacion/PREREGISTRO_CURVAS_VENCIDAS_2026-12.md. Lee del almacén público del IDEAM los últimos
230 KB de cada serie y no guarda los datos. Uso: python scripts/hidro/curvas_sin_renovar.py [resultado.json]
"""
from __future__ import annotations

import json
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "packages" / "contrato-motor"))
from contrato_motor.curva_gasto import edad_curva  # noqa: E402

BASE = "https://datos.ideam.gov.co/s3-estacionesideam/"
PREFIJO = "observaciones/historicos/csv/{v}/"
SEMILLA, MUESTRA, COLA = 1496, 300, 230_000
ACTIVA = date(2023, 1, 1)


def leer(url: str, cola: int | None = None) -> str:
    for i in range(5):
        try:
            q = urllib.request.Request(url, headers={"Range": f"bytes=-{cola}"} if cola else {})
            with urllib.request.urlopen(q, timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(3 * 2**i)
    raise RuntimeError("sin respuesta: " + url)


def estaciones(v: str) -> set[str]:
    out, tok = set(), ""
    while True:
        x = leer(BASE + "?list-type=2&prefix=" + PREFIJO.format(v=v) + (f"&continuation-token={urllib.parse.quote(tok)}" if tok else ""))
        out |= set(re.findall(rf"/(\d+)-{v}\.csv</Key>", x))
        m = re.search("<NextContinuationToken>(.*?)<", x)
        if not m:
            return out
        tok = m[1]


def serie(est: str, v: str) -> dict[date, float]:
    d = {}
    for f in leer(BASE + PREFIJO.format(v=v) + f"{est}-{v}.csv", COLA).split("\n")[1:]:  # la primera línea puede venir cortada
        c = f.split(",")
        try:
            d[date.fromisoformat(c[0][:10])] = float(c[1])
        except (ValueError, IndexError):
            continue
    return d


def edad(nivel: dict[date, float], caudal: dict[date, float]) -> dict:
    if not caudal or max(caudal) < ACTIVA:
        return {"estado": "INACTIVA"}
    comunes = set(nivel) & set(caudal)
    if not comunes or max(comunes) < ACTIVA:
        return {"estado": "NO_EVALUABLE", "motivo": "sin nivel y caudal a la vez"}
    e = edad_curva(nivel, caudal)
    if e.estado == "NO_EVALUABLE":
        return {"estado": e.estado, "motivo": e.motivo}
    return {"estado": e.estado, "edad": e.edad_anos, "desde": e.sin_cambio_desde, "ultimo": e.ultimo_ano,
            "ultimo_ano_distinto": e.ultimo_ano_distinto, "primer_ano_leido": min(comunes).year}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p, d = k / n, 1 + z * z / n
    m, e = (p + z * z / (2 * n)) / d, z * ((p * (1 - p) + z * z / (4 * n)) / n) ** 0.5 / d
    return m - e, m + e


def main() -> None:
    comunes = sorted(estaciones("Q_MEDIA_D") & estaciones("NV_MEDIA_D"))
    muestra = random.Random(SEMILLA).sample(comunes, MUESTRA)

    def una(e):
        return edad(serie(e, "NV_MEDIA_D"), serie(e, "Q_MEDIA_D"))

    control = {n: una(e) for n, e in (("Las Varas", "0025027200"), ("Las Flores", "0025027270"))}
    with ThreadPoolExecutor(4) as ex:
        R = list(ex.map(una, muestra))
    ev = [r for r in R if r["estado"] == "EVALUADA"]
    n, k = len(ev), {a: sum(r["edad"] >= a for r in ev) for a in (2, 5, 10)}
    ic = wilson(k[10], n)
    ok = control["Las Varas"].get("desde", 9999) <= 2020 and control["Las Flores"].get("desde", 0) >= 2021
    ver = "NO_EVALUABLE" if not ok else "CONFIRMADA" if ic[0] > 0.10 else "NO_CONFIRMADA" if ic[1] <= 0.10 else "NO_CONCLUYENTE"
    motivos = [r["motivo"] for r in R if r["estado"] == "NO_EVALUABLE"]
    out = {"poblacion": len(comunes), "muestra": MUESTRA, "inactivas": sum(r["estado"] == "INACTIVA" for r in R),
           "no_evaluables": {m: motivos.count(m) for m in sorted(set(motivos))}, "evaluadas": n,
           "con_edad_minima": k, "proporcion_10": k[10] / n, "ic95_10": ic,
           "ventana_menor_de_10_anos": sum(r["ultimo"] - r["primer_ano_leido"] < 10 for r in ev),
           "ultimo_dato": {str(a): sum(r["ultimo"] == a for r in ev) for a in sorted({r["ultimo"] for r in ev})},
           "control": control, "veredicto": ver}
    s = json.dumps(out, ensure_ascii=False, indent=1)
    if len(sys.argv) > 1:
        open(sys.argv[1], "w", encoding="utf-8").write(s + "\n")
    print(s)


if __name__ == "__main__":
    main()
