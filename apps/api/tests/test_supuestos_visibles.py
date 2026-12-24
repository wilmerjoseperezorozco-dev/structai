"""#1508: la respuesta dice qué supuso el motor, y lo declarado en `supuestos_motor.json` es lo que el motor hace."""
from __future__ import annotations

import copy
import json
import math

import main as main_module
import pytest
import solicitudes_validas as sv
from contrato_motor.supuestos import CABECERA, declarados
from entrada_estricta import SIN_MOTOR
from test_robustez_entradas import cliente  # noqa: F401  (fixture)

BASES = sv.cargar()
BASES["/concreto/pantalla-multinivel"].append({**BASES["/concreto/pantalla-multinivel"][0], "nf_activo_m": 2.0})
BASES["/concreto/zapata"].append({**BASES["/concreto/zapata"][0], "asentamiento_geotecnico": {
    "total_mm": 10.0, "diferencial_mm": 3.0, "luz_entre_apoyos_m": 6.0, "tipo": "aislada", "construccion": "porticos_concreto",
    "fuente": "Estudio de suelos de muestra", "fecha": "2026-01-15"}})
SPEC = main_module.app.openapi()
COMP = SPEC["components"]["schemas"]
# Trinquete: números opcionales sin valor por defecto que aún no dicen qué pasa si faltan. Solo puede bajar.
MAX_OPCIONALES_SIN_DECLARAR = 282


def _opcionales(s, ruta="", vistos=frozenset()):
    if "$ref" in s:
        n = s["$ref"].rsplit("/", 1)[-1]
        if n in vistos:
            return
        vistos, s = vistos | {n}, COMP[n]
    for k in ("anyOf", "oneOf", "allOf"):
        for o in s.get(k, []):
            yield from _opcionales(o, ruta, vistos)
    if isinstance(s.get("items"), dict):
        yield from _opcionales(s["items"], ruta + "[]", vistos)
    for k, p in s.get("properties", {}).items():
        r = f"{ruta}.{k}" if ruta else k
        if k not in s.get("required", []) and p.get("default") is None:
            tipos = {o.get("type") for o in p.get("anyOf", [p])}
            yield r, bool(tipos & {"number", "integer"})
        yield from _opcionales(p, r, vistos)


def _por_ruta():
    for p, ops in SPEC["paths"].items():
        e = ops.get("post", {}).get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
        if e and not p.startswith(("/v1", *SIN_MOTOR)):
            yield p, dict(_opcionales(e))


CAMPOS = dict(_por_ruta())


def test_cada_declaracion_apunta_a_un_dato_opcional_que_existe():
    malos = [(r, c) for r, cs in declarados().items() for c in cs if c not in CAMPOS.get(r, {})]
    malos += [(r, c, x) for r, cs in declarados().items() for c, d in cs.items() for x in d.get("cuando", []) if x not in CAMPOS[r]]
    assert not malos


def test_trinquete_de_opcionales_sin_declarar():
    faltan = [(r, c) for r, cs in CAMPOS.items() for c, numero in cs.items() if numero and c not in declarados().get(r, {})]
    assert len(faltan) <= MAX_OPCIONALES_SIN_DECLARAR, f"{len(faltan)}: declare qué pasa si falta, en supuestos_motor.json. {faltan[-5:]}"


def lista(r):
    return {x["campo"]: x for x in json.loads(r.headers.get(CABECERA, '{"lista": []}'))["lista"]}


def _sin(cuerpo, campo):
    c = copy.deepcopy(cuerpo)
    partes, x = campo.split("."), [c]
    for p in partes[:-1]:
        x = [y.get(p.removesuffix("[]")) for y in x if isinstance(y, dict)]
        x = [z for y in x if y for z in (y if p.endswith("[]") else [y])]
    for y in x:
        y.pop(partes[-1], None)
    return c, bool(x)


def test_la_respuesta_dice_lo_que_falta_y_calla_lo_que_se_dio(cliente):  # noqa: F811
    vistos, malos = set(), []
    for ruta, campos in declarados().items():
        for base in BASES[ruta]:
            r = cliente.post(ruta, json=base)
            assert r.status_code == 200, (ruta, r.text[:200])
            for campo, d in campos.items():
                cuerpo, existe = _sin(base, campo)
                if not existe or ("cuando" in d and not any(cuerpo.get(x) is not None for x in d["cuando"])):
                    continue
                q = r if cuerpo == base else cliente.post(ruta, json=cuerpo)
                if q.status_code != 200:
                    continue                                    # en este caso el motor lo exige
                vistos.add((ruta, campo))
                if campo not in lista(q):
                    malos.append((ruta, campo))
    assert not malos
    assert not {(r, c) for r, cs in declarados().items() for c in cs} - vistos, "declaraciones que ninguna solicitud de muestra ejercita"


def _numeros(x):
    if isinstance(x, dict):
        return [n for k, v in sorted(x.items()) if k != "entrada" for n in _numeros(v)]
    if isinstance(x, list):
        return [n for v in x for n in _numeros(v)]
    return [x] if isinstance(x, (int, float)) and not isinstance(x, bool) else []


@pytest.mark.parametrize("ruta,campo,valor", [
    ("/concreto/muro-contencion", "mu_base", lambda b: math.tan(math.radians(2 * b["phi_apoyo_deg"] / 3))),
    ("/resistencia/esfuerzos", "sigma_z_mpa", lambda b: 0.0),
    ("/orquestador/edificio-3d/diseno", "carga_viva_cubierta_kpa", lambda b: b["carga_viva_kpa"]),
    ("/orquestador/edificio-3d/diseno", "carga_muerta_cubierta_kpa", lambda b: b["carga_muerta_kpa"]),
])
def test_lo_que_dice_suponer_es_lo_que_usa(cliente, ruta, campo, valor):  # noqa: F811
    base, _ = _sin(BASES[ruta][0], campo)
    sin, con = cliente.post(ruta, json=base), cliente.post(ruta, json={**base, campo: valor(base)})
    assert sin.status_code == con.status_code == 200
    assert _numeros(sin.json()["valor"]) == pytest.approx(_numeros(con.json()["valor"]), rel=1e-9)
    assert campo in lista(sin) and campo not in lista(con)


def test_bajo_el_agua_sin_peso_saturado_avisa_y_usa_el_humedo(cliente):  # noqa: F811
    b = copy.deepcopy(BASES["/concreto/tablestaca"][0])
    b["nf_activo_m"] = b["nf_pasivo_m"] = 1.0
    igual, real = copy.deepcopy(b), copy.deepcopy(b)
    for e, i, r in zip(b["estratos"], igual["estratos"], real["estratos"]):
        e.pop("gamma_sat_kn_m3", None)
        i["gamma_sat_kn_m3"], r["gamma_sat_kn_m3"] = e["gamma_kn_m3"], e["gamma_kn_m3"] + 2
    s, i, r = (cliente.post("/concreto/tablestaca", json=x).json() for x in (b, igual, real))
    assert _numeros(s["valor"]) == pytest.approx(_numeros(i["valor"])) and _numeros(s["valor"]) != pytest.approx(_numeros(r["valor"]))
    assert any("peso unitario saturado" in a for a in s["advertencias"])
    assert not any("peso unitario saturado" in a for a in r["advertencias"])


def test_las_rutas_sin_motor_y_los_errores_no_llevan_supuestos(cliente):  # noqa: F811
    assert CABECERA not in cliente.post("/concreto/zapata", json={}).headers
    motores = json.loads((sv.Path(__file__).resolve().parents[3] / "docs/motores.json").read_text(encoding="utf-8"))
    sin_motor = {r for r in motores["rutas_sin_motor"] if "post" in SPEC["paths"].get(r, {}) and CAMPOS.get(r)}
    assert not sin_motor
