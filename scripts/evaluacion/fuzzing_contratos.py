"""FZ1–FZ3 (docs/investigacion/PREREGISTRO_FUZZING_CONTRATOS_2026-12.md): daña un campo de cada solicitud válida.

Uso, con el entorno del API y sin red: python scripts/evaluacion/fuzzing_contratos.py PARTE TOTAL SALIDA.json
"""
from __future__ import annotations

import copy
import json
import math
import re
import sys
import threading
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "apps" / "api" / "tests"), str(RAIZ / "packages" / "contrato-motor")]
import solicitudes_validas as sv  # noqa: E402
import test_robustez_entradas as tr  # noqa: E402
from contrato_motor.compuerta import revisar_invocacion  # noqa: E402

DESCONOCIDO = "campo_que_no_existe"
AVISO = re.compile(r"advert|aviso|alerta|observ|nota|supuest|abst|valid|cumple|estado|borde", re.I)


def ramas(s, v, comp, ruta=()):
    """(ruta, esquema) de cada objeto con propiedades declaradas; de una lista, solo el primer elemento."""
    rama = next((o for o in sv.opciones(s, comp) if sv._encaja(o, v, comp)), None)
    if rama is None:
        return
    if isinstance(v, dict):
        if rama.get("properties"):
            yield ruta, rama
        for k, p in rama.get("properties", {}).items():
            if k in v:
                yield from ramas(p, v[k], comp, ruta + (k,))
    elif isinstance(v, list) and v:
        yield from ramas((rama.get("prefixItems") or [rama.get("items", {})])[0], v[0], comp, ruta + (0,))


def sin(cuerpo, ruta):
    c = copy.deepcopy(cuerpo)
    d = c
    for k in ruta[:-1]:
        d = d[k]
    del d[ruta[-1]]
    return c


def avisos(r):
    return sorted(str(kv) for kv in sv._salida(r).items() if AVISO.search(sv.nombre(kv[0])))


def main(parte: int, total: int, salida: str) -> None:
    f = tr.cliente
    vivo = (f.__wrapped__ if hasattr(f, "__wrapped__") else f.__pytest_wrapped__.obj)()  # con referencia: si se pierde, se reactiva el limitador
    cliente = next(vivo)
    n = dict.fromkeys(("A1", "A2", "A3", "A4", "A5", "A6", "A7", "validas"), 0)
    fallos, compuerta = [], {"danadas": 0, "no_detenidas": [], "validas": 0, "frenadas": []}
    a6, a7 = [], []

    def enviar(path, cuerpo):
        caja: list = []
        t = time.time()
        h = threading.Thread(target=lambda: caja.append(cliente.post(path, content=json.dumps(cuerpo), headers={"content-type": "application/json"})), daemon=True)
        h.start()
        h.join(20)
        if not caja:
            return None
        caja[0].tardo = time.time() - t
        return caja[0]

    def exigir(at, path, campo, cuerpo):
        n[at] += 1
        r = enviar(path, cuerpo)
        if r is None or r.status_code >= 500 or r.status_code < 400 or r.status_code == 429:  # 429 no es un rechazo del dato
            fallos.append([at, path, campo, None if r is None else r.status_code, "" if r is None else r.text[:160]])

    for path, esquema, comp in tr.CASOS[parte::total]:
        vistos = set()
        for cuerpo in sv.cargar()[path]:
            r1, r2 = enviar(path, cuerpo), enviar(path, cuerpo)
            n["validas"] += 1
            compuerta["validas"] += 1
            rev = revisar_invocacion(esquema, cuerpo, comp)
            if rev.estado != "LISTA":
                compuerta["frenadas"].append([path, rev.model_dump(exclude={"asumidos"})])
            if r1 is None or r2 is None or r1.status_code != 200:
                fallos.append(["base", path, "", None if r1 is None else r1.status_code, ""])
                continue
            n["A5"] += 1
            if re.search(r"\bNaN\b|\bInfinity\b", r1.text[:10**6]) and "json" in r1.headers.get("content-type", ""):
                fallos.append(["salida", path, "", 200, "NaN o Infinity en la respuesta"])
            base, otra = sv._salida(r1), sv._salida(r2)
            ruido = {k for k in base if base[k] != otra.get(k)}
            if ruido:
                fallos.append(["A5", path, "", 200, str(sorted(sv.nombre(k) for k in ruido)[:6])])
            av = avisos(r1)
            for ruta, rama in ramas(esquema, cuerpo, comp):
                pre = sv.nombre(ruta)
                if ("A2", pre) not in vistos:
                    vistos.add(("A2", pre))
                    malo = sv.cambiar(cuerpo, ruta + (DESCONOCIDO,), 1)
                    exigir("A2", path, pre, malo)
                    compuerta["danadas"] += 1
                    if revisar_invocacion(esquema, malo, comp).estado == "LISTA":
                        compuerta["no_detenidas"].append(["A2", path, pre])
                obj = cuerpo
                for k in ruta:
                    obj = obj[k]
                for k in rama["properties"]:
                    c = sv.nombre(ruta + (k,))
                    if k not in obj or ("q", c) in vistos:
                        continue
                    vistos.add(("q", c))
                    malo = sin(cuerpo, ruta + (k,))
                    if k in rama.get("required", []):
                        exigir("A1", path, c, malo)
                        compuerta["danadas"] += 1
                        if revisar_invocacion(esquema, malo, comp).estado == "LISTA":
                            compuerta["no_detenidas"].append(["A1", path, c])
                    else:
                        r = enviar(path, malo)
                        if r is None or r.status_code >= 500:
                            fallos.append(["A7", path, c, None if r is None else r.status_code, ""])
                        elif r.status_code == 200:
                            n["A7"] += 1
                            if {q: z for q, z in sv._salida(r).items() if q not in ruido} != {q: z for q, z in base.items() if q not in ruido} and avisos(r) == av:
                                a7.append([path, c])
            for ruta, v, ops in sv.hojas(esquema, cuerpo, comp):
                c = sv.nombre(ruta)
                if not isinstance(v, (int, float)) or isinstance(v, bool) or ("n", c) in vistos:
                    continue
                vistos.add(("n", c))
                if not any(o.get("type") == "boolean" for o in ops):
                    malo = sv.cambiar(cuerpo, ruta, True)
                    exigir("A3", path, c, malo)
                    if revisar_invocacion(esquema, malo, comp).estado != "RECHAZADA":
                        compuerta["no_detenidas"].append(["A3", path, c])
                exigir("A4", path, c, sv.cambiar(cuerpo, ruta, math.nan))
                exigir("A4", path, c, sv.cambiar(cuerpo, ruta, -math.inf))
                if v and any(o.get("type") == "number" for o in ops):
                    r = enviar(path, sv.cambiar(cuerpo, ruta, v * 1000))
                    if r is None or r.status_code >= 500 or r.status_code == 429:
                        fallos.append(["A6", path, c, None if r is None else r.status_code, "" if r is None else r.text[:160]])
                    else:
                        n["A6"] += 1
                        if r.status_code == 200 and avisos(r) == av:
                            a6.append([path, c])
    Path(salida).write_text(json.dumps({"n": n, "fallos": fallos, "compuerta": compuerta, "a6_sin_aviso": a6, "a7_sin_aviso": a7}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(parte, n, "fallos", len(fallos))


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3])
