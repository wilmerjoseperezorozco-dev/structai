"""E3b (#302): comparación apareada de dos modelos locales sobre las pruebas `pytest -m llm`.

Lee los registros del complemento de pytest (una línea por llamada y por intento) y aplica el análisis fijado en
docs/evaluacion/PREREGISTRO_E3B_QWEN35_9B.md. Los registros quedan en local; aquí solo salen totales y casos por nombre.
Uso: python e3b_comparar.py LINEA_BASE.jsonl CANDIDATO.jsonl [SALIDA.json [FASE2.jsonl]]
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "packages" / "eval-stats"))
from src.estadistica import ic_wilson, mcnemar_exacto  # noqa: E402

SEMILLA, REPLICAS, CASOS = 20261127, 10_000, 142
NUM_CTX = 16384


def leer(ruta):
    filas = [json.loads(x) for x in Path(ruta).read_text(encoding="utf-8").splitlines() if x.strip()]
    return [f for f in filas if f["tipo"] == "resultado"], [f for f in filas if f["tipo"] == "llamada"]


def por_caso(resultados):
    """{prueba: {primero, final, intentos}}; el final es el último intento (hasta un reintento)."""
    casos = {}
    for r in resultados:
        c = casos.setdefault(r["prueba"], {})
        if r["intento"] in c:
            raise ValueError(f"intento repetido en {r['prueba']}: el registro mezcla corridas")
        c[r["intento"]] = r["resultado"] == "passed"
    return {p: {"primero": c[min(c)], "final": c[max(c)], "intentos": len(c)} for p, c in casos.items()}


def bateria(prueba):
    archivo = prueba.split("::")[0].lower()
    return "nsr10" if "nsr10" in archivo else "motores" if "motor" in archivo else "resto"


def dif_ic(base, cand, semilla=SEMILLA, replicas=REPLICAS):
    """Diferencia apareada de proporciones (candidato − base) con IC 95 % por bootstrap de pares."""
    d = np.asarray(cand, float) - np.asarray(base, float)
    rng = np.random.default_rng(semilla)
    medias = d[rng.integers(0, len(d), (replicas, len(d)))].mean(axis=1)
    return float(d.mean()), [float(x) for x in np.percentile(medias, [2.5, 97.5])]


def decision(ic):
    return "MEJORA" if ic[0] > 0 else "PEOR" if ic[1] < 0 else "SIN_DIFERENCIA_DETECTADA"


def efecto_minimo_detectable(n, discordantes, potencia=0.80):
    """Aproximación normal para McNemar (la de analizar_fase2.py). None sin discordantes: no se puede estimar."""
    return None if not discordantes else float((stats.norm.ppf(0.975) + stats.norm.ppf(potencia)) * math.sqrt(discordantes) / n)


def infraestructura(llamadas):
    """Pruebas con alguna llamada que falló por el servicio y no por el modelo."""
    return sorted({x["prueba"] for x in llamadas if x.get("error") or x.get("http") != 200})


def describir(llamadas):
    s = np.array([x["segundos"] for x in llamadas])
    entrada = np.array([x["tokens_entrada"] for x in llamadas if x.get("tokens_entrada")])
    return {"llamadas": len(llamadas), "horas_llamadas": round(float(s.sum()) / 3600, 2), "p50_s": float(np.percentile(s, 50)),
            "p95_s": float(np.percentile(s, 95)), "entrada_max_tokens": int(entrada.max()),
            "cerca_de_la_ventana": int((entrada > 0.95 * NUM_CTX).sum()),
            "cortadas_por_num_predict": sum(x.get("fin") == "length" for x in llamadas),
            "respuestas_vacias": sum(not (x.get("respuesta") or "").strip() for x in llamadas)}


def comparar(base, cand, casos_esperados=CASOS):
    (rb, lb), (rc, lc) = base, cand
    cb, cc = por_caso(rb), por_caso(rc)
    if set(cb) != set(cc) or len(cb) != casos_esperados:
        raise ValueError(f"los brazos no son comparables: {len(cb)} y {len(cc)} casos; se esperaban los mismos {casos_esperados}")
    fuera = sorted(set(infraestructura(lb)) | set(infraestructura(lc)))
    casos = sorted(set(cb) - set(fuera))

    def bloque(nombres, clave):
        b, c = [cb[p][clave] for p in nombres], [cc[p][clave] for p in nombres]
        dif, ic = dif_ic(b, c)
        return {"n": len(nombres), "base": sum(b), "candidato": sum(c), "base_wilson": list(ic_wilson(sum(b), len(b))),
                "candidato_wilson": list(ic_wilson(sum(c), len(c))), "diferencia": dif, "ic95": ic,
                "mcnemar": {k: None if isinstance(v, float) and not math.isfinite(v) else v for k, v in mcnemar_exacto(b, c).items()},
                "minimo_detectable_80": efecto_minimo_detectable(len(b), sum(x != y for x, y in zip(b, c))),
                "mejora_maxima_posible": 1 - sum(b) / len(b)}
    principal = bloque(casos, "final")
    return {"decision": decision(principal["ic95"]), "principal": principal, "primer_intento": bloque(casos, "primero"),
            "por_bateria": {k: bloque([p for p in casos if bateria(p) == k], "final") for k in sorted({bateria(p) for p in casos})},
            "infraestructura": fuera, "reintentos": {"base": sum(c["intentos"] > 1 for c in cb.values()),
                                                     "candidato": sum(c["intentos"] > 1 for c in cc.values())},
            "solo_candidato": [p for p in casos if cc[p]["final"] and not cb[p]["final"]],
            "solo_base": [p for p in casos if cb[p]["final"] and not cc[p]["final"]],
            "fallan_los_dos": [p for p in casos if not cb[p]["final"] and not cc[p]["final"]],
            "llamadas": {"base": describir(lb), "candidato": describir(lc)}}


def frente_al_maestro(cand, ruta_fase2):
    """Solo descriptivo: aprobación del candidato y del maestro sobre las preguntas comunes, modo índice local."""
    maestro = {}
    for x in map(json.loads, filter(str.strip, Path(ruta_fase2).read_text(encoding="utf-8").splitlines())):
        if x["modo"] == "local":
            maestro[x["id"].split(":", 1)[1]] = bool(x["aprueba"])
    alumno = {p.split("[")[-1].rstrip("]"): c["final"] for p, c in por_caso(cand[0]).items()}
    comunes = sorted(set(maestro) & set(alumno))
    return {"n": len(comunes), "candidato": sum(alumno[i] for i in comunes), "maestro": sum(maestro[i] for i in comunes)}


if __name__ == "__main__":
    r = comparar(leer(sys.argv[1]), leer(sys.argv[2]))
    if len(sys.argv) > 4:
        r["maestro_descriptivo"] = {"base": frente_al_maestro(leer(sys.argv[1]), sys.argv[4]),
                                    "candidato": frente_al_maestro(leer(sys.argv[2]), sys.argv[4])}
    texto = json.dumps(r, ensure_ascii=False, indent=1, default=float, allow_nan=False)
    print(texto)
    if len(sys.argv) > 3:
        Path(sys.argv[3]).write_text(texto + "\n", encoding="utf-8")
