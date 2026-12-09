"""Teoría A-v2 (#631): F_torr para los municipios de las regiones Andina, Pacífica y Orinoquía.

Misma definición y mismo código que P-A2 (`pa2_ftorr_caribe.ftorr`, sin cambios): Copernicus DSM GLO-30 leído por
red sin guardar rásteres, microcuencas de 2–100 km², torrenciales si pendiente ≥ 5 % y Tc Kirpich ≤ 120 min.
Prerregistro: scripts/satelite/PRERREGISTRO_AV2_SATURACION.md. La caché por municipio permite reanudar.

Uso (venv geo):  python -I scripts/satelite/av2_ftorr_regiones.py [--regiones Andina,Pacifica,Orinoquia]
                 -> _cache/ftorr/<código>.json y av2_ftorr_regiones.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

from extraer_dem_poligonos import poligonos  # noqa: E402
from pa2_ftorr_caribe import CACHE, ftorr  # noqa: E402

SALIDA = AQUI / "av2_ftorr_regiones.json"
REGIONES = {"Andina": ["05", "11", "15", "17", "25", "41", "54", "63", "66", "68", "73"],
            "Pacifica": ["19", "27", "52", "76"], "Orinoquia": ["50", "81", "85", "99"]}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--regiones", default="Andina,Pacifica,Orinoquia")
    regs = ap.parse_args().regiones.split(",")
    CACHE.mkdir(parents=True, exist_ok=True)
    deptos = [d for r in regs for d in REGIONES[r]]
    codigos = {m["codigo"] for m in json.loads((AQUI / "dem_poligonos_colombia.json").read_text(encoding="utf-8"))["municipios"]
               if m["codigo"][:2] in deptos}
    feats = {f["properties"]["CODIGO"]: f for d in deptos for f in poligonos(d)}
    faltan = sorted(codigos - set(feats))
    if faltan:
        print("sin polígono:", faltan)
    t0 = time.time()
    for k, cod in enumerate(sorted(codigos & set(feats)), 1):
        dest = CACHE / f"{cod}.json"
        if dest.exists():
            continue
        try:
            r = ftorr(feats[cod]["geometry"], CACHE / "_dem.tif")
            r["codigo"] = cod
            dest.write_text(json.dumps(r), encoding="utf-8")
            print(f"{k}/{len(codigos)} {cod} F_torr={r['F_torr']:.3f} {time.time() - t0:.0f}s", flush=True)
        except Exception as e:                    # se registra y se sigue; se reintenta en la siguiente corrida
            print(f"{k}/{len(codigos)} {cod} ERROR {type(e).__name__}: {e}", flush=True)
    res = [json.loads((CACHE / f"{c}.json").read_text(encoding="utf-8")) for c in sorted(codigos) if (CACHE / f"{c}.json").exists()]
    SALIDA.write_text(json.dumps({"prerregistro": "scripts/satelite/PRERREGISTRO_AV2_SATURACION.md",
                                  "fuente": "Copernicus DSM GLO-30 (lectura por red) + polígonos IGAC (ANH)",
                                  "n": len(res), "municipios": res}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("listo", len(res), "de", len(codigos))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
