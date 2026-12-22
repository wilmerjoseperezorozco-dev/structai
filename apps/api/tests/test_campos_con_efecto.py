"""#1356: todo campo que un endpoint de cálculo recibe cambia algo de la respuesta, o está aquí con su motivo.

Un campo que se acepta y no se usa engaña: quien lo llena cree que el resultado lo tuvo en cuenta. Se parte de una solicitud
válida, se cambia UN campo por otro valor aceptado (200) y se compara la respuesta completa.
Límites: solo mira los campos presentes en las solicitudes grabadas y el primer elemento de cada lista, y «cambia algo» no
significa que el cambio sea correcto: eso lo prueba cada motor.
"""
from __future__ import annotations

from fnmatch import fnmatchcase

import pytest

import solicitudes_validas as sv
from test_robustez_entradas import CASOS, cliente  # noqa: F401  (cliente es la fixture)

BASES = sv.cargar()

# (endpoint, campos, por qué no cambian la respuesta). Agregar uno exige explicar por qué no engaña a quien lo llena.
SIN_EFECTO: list[tuple[str, tuple[str, ...], str]] = [
    ("/acero-frio/perfil-c/*", ("perfil.Fu_MPa", "Fu_MPa", "Fy_MPa"),
     "Perfil compartido: Fu solo entra en tensión, y las propiedades geométricas no dependen del material (sí se valida Fu ≥ Fy)."),
    ("/fluidos/*", ("propiedades.viscosidad_dinamica_pa_s",),
     "Fluido compartido: la hidrostática y los balances sin fricción no dependen de la viscosidad."),
    ("/fluidos/aceleracion", ("altura_tanque_m",), "Solo decide la abstención por derrame."),
    ("/fluidos/compuerta-fondo", ("profundidad_aguas_abajo_m",), "Solo decide la abstención por vena ahogada."),
    ("/fluidos/medidor-presion", ("presion_vapor_pa_abs",), "Solo decide la abstención por cavitación."),
    ("/analisis/*", ("caso.nombre",), "Etiqueta de quien llama."),
    ("/suelos/envolvente", ("ensayos.[].identificador",), "Etiqueta de quien llama."),
    ("/gerencia/economia/sensibilidad", ("alternativa.nombre",), "Etiqueta de quien llama."),
    ("/analisis/cross", ("elementos.[].A",), "El método desprecia la deformación axial."),
    ("/analisis/metodo-fuerzas", ("elementos.[].A",), "En la solicitud grabada (viga con carga transversal) no hay fuerza axial."),
    ("/analisis/trabajo-virtual", ("elementos.[].A",), "En la solicitud grabada (ménsula con carga transversal) no hay fuerza axial."),
    ("/analisis/lineas-influencia", ("elementos.[].A",), "En la solicitud grabada (viga con carga transversal) no hay fuerza axial."),
    ("/analisis/cargas-tributarias", ("elementos.[].j",),
     "La estructura solo se usa para comprobar el equilibrio global, que no depende de cómo se conecten las columnas."),
    ("/analisis/cargas-tributarias", ("avaluo.no_estructurales.altura_entre_pisos_m",), "Solo decide si se admiten los mínimos de B.3.4.3 (< 3 m)."),
    ("/cargas/avaluo", ("no_estructurales.altura_entre_pisos_m",), "Solo decide si se admiten los mínimos de B.3.4.3 (< 3 m)."),
    ("/analisis/edificio-3d/fhe", ("pisos.[].peso_sismico_kn",), "Aquí las fuerzas Fs se declaran; el peso solo se valida contra la carga vertical."),
    ("/analisis/edificio-3d/espectral", ("edificio.pisos.[].fs_?_kn",), "El contrato dice que se ignoran: se recalculan con el periodo del modelo."),
    ("/concreto/columna", ("nudo.interior",), "ΣMnb ya llega sumada para ese nudo: interior o exterior no la cambia."),
    ("/incendios/hidraulica", ("longitudes_equivalentes.[].dn",), "Catálogo de accesorios: renombrar uno que la red grabada no usa no cambia nada."),
    ("/gerencia/evm/portafolio", ("projects.[].duration_months", "projects.[].snapshots.[].incidents", "projects.[].snapshots.[].period"),
     "Proyecto compartido con otros endpoints: el resumen compara KPI del último corte, no plazos ni incidentes."),
    ("/gerencia/ml/*", ("anomaly_threshold", "kpi", "n_ahead", "project.*"),
     "Los cinco endpoints comparten una solicitud (`ProjectSeriesRequest`) y cada uno usa una parte."),
]


# Endpoint lento (≈4 s por solicitud) cuyos campos compartidos ya se prueban en otro que recibe el mismo edificio.
PROBADOS_EN = {"/orquestador/edificio-3d/cimentacion": "/orquestador/edificio-3d/diseno"}


def _campos(path: str) -> set[str]:
    e, comp = next((e, comp) for p, e, comp in CASOS if p == path)
    return {sv.nombre(h[0]) for b in BASES[path] for h in sv.hojas(e, b, comp)}


def motivo(path: str, campo: str) -> str | None:
    literal = campo.replace("[]", "#")                                    # en fnmatch los corchetes son una clase de caracteres
    return next((m for p, cs, m in SIN_EFECTO if fnmatchcase(path, p)
                 and any(fnmatchcase(literal, c.replace("[]", "#")) for c in cs)), None)


def sin_efecto(enviar, path: str, esquema: dict, comp: dict) -> list[str]:
    con: set[str] = set()
    sin: set[str] = set()
    aparte = _campos(PROBADOS_EN[path]) if path in PROBADOS_EN else set()
    for cuerpo in BASES[path]:
        hojas = [h for h in sv.hojas(esquema, cuerpo, comp) if sv.nombre(h[0]) not in aparte and not motivo(path, sv.nombre(h[0]))]
        r = sv.efectos(enviar, cuerpo, hojas, con)
        con |= {n for n, cambia in r.items() if cambia}
        sin |= {n for n, cambia in r.items() if not cambia}
    return sorted(sin - con)


@pytest.mark.parametrize("path,esquema,comp", CASOS, ids=[c[0] for c in CASOS])
def test_todo_campo_cambia_la_respuesta(cliente, path, esquema, comp):  # noqa: F811
    faltan = sin_efecto(lambda b: cliente.post(path, json=b), path, esquema, comp)
    assert not faltan, (f"{path} acepta {faltan} y la respuesta no cambia. Úselo, quítelo o devuélvalo; si es condicional, agregue "
                        "una solicitud que lo active a solicitudes_validas.json; si no engaña, explíquelo en SIN_EFECTO.")


def test_las_excepciones_siguen_existiendo():
    vivas = {(p, sv.nombre(h[0])) for p, e, comp in CASOS for b in BASES[p] for h in sv.hojas(e, b, comp)}
    for p, campos, _ in SIN_EFECTO:
        for c in campos:
            assert any(fnmatchcase(q, p) and fnmatchcase(n.replace("[]", "#"), c.replace("[]", "#")) for q, n in vivas), (p, c)


def test_la_guarda_detecta_un_campo_ignorado():
    esquema = {"type": "object", "properties": {"a": {"type": "number"}, "b": {"type": "number"}}}

    class R:
        status_code, headers = 200, {"content-type": "application/json"}

        def __init__(self, b):
            self.b = b

        def json(self):
            return {"suma": self.b["a"]}
    cuerpo = {"a": 1.0, "b": 2.0}
    assert sv.efectos(R, cuerpo, list(sv.hojas(esquema, cuerpo, {})), set()) == {"a": True, "b": False}
