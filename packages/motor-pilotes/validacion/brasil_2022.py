"""Contraste de motor-pilotes con 168 pruebas de carga de Brasil (#118). Reglas en PRERREGISTRO_BRASIL_2022.md.

Datos: Gomes (2022), Zenodo 6600964, CC BY 4.0. El CSV no se versiona.
Uso (desde packages/motor-pilotes): python validacion/brasil_2022.py <Data_with_soil_type.csv> [salida.json]
"""
from __future__ import annotations

import csv
import itertools
import json
import math
import random
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from pathlib import Path

AQUI = Path(__file__).resolve().parent
for ruta in (AQUI, AQUI.parent, AQUI.parents[1] / "contrato-motor"):
    sys.path.insert(0, str(ruta))

from cycu_2025 import cov, gm, veredicto  # noqa: E402
from src.arena_spt import EstratoSPT  # noqa: E402
from src.axial import Estrato, Pilote  # noqa: E402
from src.mixto import capacidad_mixta  # noqa: E402

SEMILLA, N_BOOT, MIN_GRUPO = 20261224, 2000, 10
DB_LIMITE = 10.6      # diámetros: desde ahí gobierna el límite de punta de Meyerhof (400/38 = 10,5)


@dataclass(frozen=True)
class Supuestos:
    energia: float = 1.2
    gamma: float = 18.0
    nf_frac: float | None = 0.5      # fracción de L; None = sin nivel freático
    db_m: float | None = None        # None = DB_LIMITE diámetros
    su_por_n60: float = 5.0          # kPa; solo en la parte exploratoria


RANGO = {"energia": (1.0, 1.4), "gamma": (16.0, 20.0), "nf_frac": (0.0, None), "db_m": (1.0, None)}


def suelo_motor(nombre: str) -> str:
    n = nombre.strip().lower()
    if n.startswith("areia"):
        return "arena"
    return "limo_no_plastico" if n == "silte arenoso" else "cohesivo"


def leer(ruta: Path) -> list[dict]:
    filas = []
    for r in csv.DictReader(ruta.open(encoding="utf-8")):
        filas.append({"id": r["N_pile"], "suelo_fuste": r["Solo_L_Dq"], "suelo_punta": r["Solo_P_Dq"],
                      "n_fuste": float(r["SPT_L_Dq"]), "n_punta": float(r["SPT_P_Dq"]), "L": float(r["L"]),
                      "D": float(r["D"]) / 100.0, "medido_kn": float(r["Qu"])})
    return filas


def _estrato(suelo: str, espesor: float, n: float, s: Supuestos):
    clase, n60 = suelo_motor(suelo), n * s.energia
    if clase == "cohesivo":
        return Estrato(espesor_m=espesor, gamma_kn_m3=s.gamma, gamma_sat_kn_m3=s.gamma + 1.0,
                       comportamiento="no_drenado", su_kpa=s.su_por_n60 * n60)
    return EstratoSPT(espesor_m=espesor, gamma_kn_m3=s.gamma, gamma_sat_kn_m3=s.gamma + 1.0, n60=n60, suelo=clase)


def calculado_kn(f: dict, s: Supuestos) -> float:
    db = min(DB_LIMITE * f["D"] if s.db_m is None else s.db_m, 0.9 * f["L"])
    estratos = [_estrato(f["suelo_fuste"], f["L"] - db, f["n_fuste"], s),
                _estrato(f["suelo_punta"], db + 10 * f["D"], f["n_punta"], s)]
    pilote = Pilote(seccion="circular", ancho_m=f["D"], longitud_m=f["L"], tipo="hincado")
    nf = None if s.nf_frac is None else s.nf_frac * f["L"]
    return capacidad_mixta(estratos, pilote, nivel_freatico_m=nf, combinacion="cm_cv_normal")["q_ult_kn"]


def resumen(filas: list[dict], s: Supuestos) -> dict:
    d = [{**f, "calc": calculado_kn(f, s)} for f in filas]
    for f in d:
        f["lam"] = f["medido_kn"] / f["calc"]
    rng = random.Random(SEMILLA)
    b = sorted(gm(rng.choices(d, k=len(d))) for _ in range(N_BOOT))
    lo, hi = b[int(0.025 * N_BOOT)], b[int(0.975 * N_BOOT)]
    err = [100 * (f["calc"] / f["medido_kn"] - 1) for f in d]
    return {"n": len(d), "lambda": gm(d), "ic95": [lo, hi], "cov": cov(d), "error_medio_pct": sum(err) / len(d),
            "error_medio_abs_pct": sum(map(abs, err)) / len(d), "sobrestima_pct": 100 * sum(e > 0 for e in err) / len(d),
            "veredicto": veredicto(lo, hi)}


def esquinas() -> list[Supuestos]:
    return [replace(Supuestos(), **dict(zip(RANGO, v))) for v in itertools.product(*RANGO.values())]


def veredicto_robusto(central: str, de_esquinas: list[str]) -> str:
    clases = {v.split(":")[0].split(" ")[0] for v in (central, *de_esquinas)}
    return central if len(clases) == 1 else "NO CONCLUYENTE: depende de datos que la base no trae"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    filas = leer(Path(sys.argv[1]))
    gran = [f for f in filas if "cohesivo" not in (suelo_motor(f["suelo_fuste"]), suelo_motor(f["suelo_punta"]))]
    resto = [f for f in filas if f not in gran]
    esq = [resumen(gran, s) for s in esquinas()]
    central = resumen(gran, Supuestos())
    grupos = defaultdict(list)
    for f in filas:
        grupos[f"fuste {suelo_motor(f['suelo_fuste'])} / punta {suelo_motor(f['suelo_punta'])}"].append(f)
    sal = {"principal_granular": central,
           "rango_lambda": [min(e["lambda"] for e in esq), max(e["lambda"] for e in esq)],
           "veredictos_esquinas": Counter(e["veredicto"].split(":")[0] for e in esq),
           "veredicto": veredicto_robusto(central["veredicto"], [e["veredicto"] for e in esq]),
           "exploratorio_su_supuesto": {f"Su={k:g}·N60": resumen(resto, Supuestos(su_por_n60=k)) for k in (4.0, 5.0, 6.0)},
           "por_suelo": {k: resumen(v, Supuestos()) if len(v) >= MIN_GRUPO else {"n": len(v)} for k, v in sorted(grupos.items())}}
    for d in (*sal["exploratorio_su_supuesto"].values(), *sal["por_suelo"].values()):
        d.pop("veredicto", None)
    t = json.dumps(sal, ensure_ascii=False, indent=1, default=lambda x: x)
    t = json.dumps(json.loads(t, parse_float=lambda x: round(float(x), 3)), ensure_ascii=False, indent=1)
    print(t)
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(t + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
