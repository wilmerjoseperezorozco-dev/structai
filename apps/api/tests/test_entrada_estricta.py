"""#1507: ninguna ruta de cálculo acepta `true` o `false` como número, y los booleanos legítimos siguen pasando."""
from __future__ import annotations

import copy

import solicitudes_validas as sv
from test_robustez_entradas import cliente  # noqa: F401  (fixture)

BASES = sv.cargar()


def test_verdadero_no_entra_como_numero(cliente):  # noqa: F811
    malo = copy.deepcopy(BASES["/concreto/zapata"][0])
    malo["q_adm_kpa"] = True
    r = cliente.post("/concreto/zapata", json=malo)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "q_adm_kpa"]


def test_en_un_dato_anidado_y_en_una_lista(cliente):  # noqa: F811
    malo = copy.deepcopy(BASES["/pilotes/capacidad"][0])
    malo["estratos"][0]["espesor_m"] = True
    r = cliente.post("/v1/pilotes/capacidad", json=malo)
    assert r.status_code == 422 and "estratos[0]" in r.json()["detail"][0]["loc"]


def test_los_booleanos_del_contrato_pasan(cliente):  # noqa: F811
    con_booleano = [(p, b) for p, bs in BASES.items() for b in bs if "True" in repr(b) or "False" in repr(b)]
    assert len(con_booleano) > 5
    malos = [(p, r.json()) for p, b in con_booleano if (r := cliente.post(p, json=b)).status_code != 200]
    assert not malos, malos[:3]


def test_json_danado_sigue_dando_422(cliente):  # noqa: F811
    r = cliente.post("/concreto/zapata", content=b'{"q_adm_kpa": true', headers={"content-type": "application/json"})
    assert r.status_code == 422
