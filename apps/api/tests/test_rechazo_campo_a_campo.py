"""#1341: cada endpoint de cálculo rechaza (422) una solicitud válida a la que se le daña UN solo campo.

Es distinto de `test_robustez_entradas.py`, que solo demuestra que nada se cae con cuerpos extremos. Aquí:
  - la base responde 200, así que el 422 se debe al campo cambiado y no a otro;
  - solo se exige rechazo de lo que el contrato prohíbe: fuera de sus límites, NaN, infinito o fuera de su lista. Un campo sin
    límite declarado no se prueba (los cuenta el trinquete R3) y un negativo no se supone inválido;
  - las variantes de anyOf/oneOf se cubren con las bases que las usan.
No demuestra que el resultado sea correcto: eso lo hacen las pruebas de cada motor.
"""
from __future__ import annotations

import inspect
import json
import typing

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

import solicitudes_validas as sv
from test_robustez_entradas import CASOS, cliente, main_module  # noqa: F401  (cliente es la fixture)

BASES = sv.cargar()
JSON = {"content-type": "application/json"}


def _enviar(c, path):
    return lambda cuerpo: c.post(path, content=json.dumps(cuerpo), headers=JSON)      # json.dumps escribe NaN e Infinity


def test_todo_endpoint_de_calculo_tiene_una_solicitud_valida():
    rutas = {c[0] for c in CASOS}
    assert not rutas - set(BASES), f"agregue una solicitud válida a {sv.ARCHIVO.name}: {sorted(rutas - set(BASES))}"
    assert not set(BASES) - rutas, f"endpoints que ya no existen: {sorted(set(BASES) - rutas)}"


@pytest.mark.parametrize("path,esquema,comp", CASOS, ids=[c[0] for c in CASOS])
def test_un_solo_campo_invalido_se_rechaza(cliente, path, esquema, comp):  # noqa: F811
    enviar = _enviar(cliente, path)
    for i, b in enumerate(BASES[path]):
        r = enviar(b)
        assert r.status_code == 200, f"la base {i} ya no es válida: {r.status_code} {r.text[:300]}"
    _, fallas = sv.fallas_de_rechazo(enviar, esquema, comp, BASES[path])
    assert not fallas, "\n".join(fallas)


# ── R3: ningún modelo de entrada con decimales acepta NaN o infinito, tampoco en campos opcionales que las bases no usan ──
def _modelos_de_entrada() -> set[type[BaseModel]]:
    vistos: set[type[BaseModel]] = set()

    def anotar(t):
        if inspect.isclass(t) and issubclass(t, BaseModel):
            if t in vistos:
                return
            vistos.add(t)
            for f in t.model_fields.values():
                anotar(f.annotation)
        for a in typing.get_args(t):
            anotar(a)

    def rutas(rs):
        for r in rs:
            if hasattr(r, "body_field"):
                if r.body_field is not None:
                    anotar(r.body_field.field_info.annotation)
            else:
                interno = getattr(r, "original_router", None) or getattr(r, "routes", None)
                if interno is not None:
                    rutas(interno if isinstance(interno, list) else interno.routes)

    rutas(main_module.app.routes)
    return vistos


def _tiene_decimal(t) -> bool:
    return t is float or any(_tiene_decimal(a) for a in typing.get_args(t))


def _protegido(f) -> bool:
    """El campo escalar se protege solo: `allow_inf_nan=False` propio, o mínimo y máximo (que también rechazan NaN e infinito).

    Así no hay que tocar archivos fijados por un paquete de evidencia revisado (caudal_regional, licuación SPT)."""
    if any(typing.get_origin(a) in (list, tuple, dict) for a in (f.annotation, *typing.get_args(f.annotation))):
        return False
    limites = {type(m).__name__ for m in f.metadata}
    return (any(getattr(m, "allow_inf_nan", None) is False for m in f.metadata)
            or (bool(limites & {"Ge", "Gt"}) and bool(limites & {"Le", "Lt"})))


def test_todo_modelo_de_entrada_con_decimales_prohibe_nan_e_infinito():
    modelos = _modelos_de_entrada()
    assert len(modelos) > 300, f"solo {len(modelos)} modelos: ¿cambió la forma de recorrer las rutas?"
    faltan = sorted(f"{m.__module__}.{m.__name__}" for m in modelos
                    if not m.__name__.startswith("Body_")                          # formularios: el límite va en cada Form(...)
                    and m.model_config.get("allow_inf_nan") is not False
                    and any(_tiene_decimal(f.annotation) and not _protegido(f)
                            for f in m.model_fields.values()))
    assert not faltan, f"agregue model_config = ConfigDict(allow_inf_nan=False): {faltan}"


def test_el_formulario_de_apu_rechaza_nan_e_infinito(cliente):  # noqa: F811
    for malo in ("nan", "inf"):
        assert cliente.post("/apu/calculate", data={"actividad_id": "C.COL.40X30", "cantidad": malo}).status_code == 422


def test_protegido_distingue_los_campos_que_dejan_pasar_nan_o_infinito():
    class M(BaseModel):
        a: float = Field(ge=0, le=1)
        b: typing.Optional[float] = Field(None, ge=0, allow_inf_nan=False)
        c: float = Field(ge=0)
        d: typing.List[float] = Field(min_length=1)

    assert [_protegido(f) for f in M.model_fields.values()] == [True, True, False, False]


# ── La guarda detecta lo que dice detectar ─────────────────────────────────────────────────────────────────────────
class _Bien(BaseModel):
    b_m: float = Field(gt=0, le=10, allow_inf_nan=False)
    tipo: typing.Literal["a", "b"]



@pytest.mark.parametrize("campo", ["b_m", "tipo", None])
def test_mutacion_un_endpoint_que_ignora_un_limite_hace_fallar_la_guarda(campo):
    app = FastAPI()

    @app.post("/x")
    def x(req: dict):
        datos = {**req, campo: {"b_m": 1.0, "tipo": "a"}[campo]} if campo else req    # tapa la violación de ese campo y calcula igual
        try:
            _Bien(**datos)
        except ValueError:
            from fastapi import HTTPException
            raise HTTPException(422)
        return {"ok": True}

    enviar = _enviar(TestClient(app), "/x")
    total, fallas = sv.fallas_de_rechazo(enviar, _Bien.model_json_schema(), {}, [{"b_m": 1.0, "tipo": "a"}])
    assert total == 6                                                  # b_m: mínimo, máximo, NaN, infinito y «NaN»; tipo: lista
    assert len(fallas) == {"b_m": 5, "tipo": 1, None: 0}[campo] and all(f.startswith(str(campo)) for f in fallas)
