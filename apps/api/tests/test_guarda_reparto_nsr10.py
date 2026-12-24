"""Las preguntas de la NSR-10 deben buscar en la norma aunque el reparto por parecido elija mal (R26, #1540).

El 2026-09-28 un cambio del reparto bajó del 86 % al 20 % las preguntas del banco que llegaban a la norma. Se había
aprobado con 23 casos y uno solo era de la NSR-10. Aquí el parecido se sustituye por el peor caso: siempre el mismo tema."""
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[3]
for d in ("packages/structai", "packages/contrato-motor", "scripts/evaluacion"):
    sys.path.insert(0, str(RAIZ / d))

import dataset_baseline_nsr10 as banco  # noqa: E402
import motor_router_contrastivo as contrastivo  # noqa: E402
import rag_multi_norma as r  # noqa: E402

PREGUNTAS = list(dict.fromkeys(x["pregunta"] for v in vars(banco).values()
                               if isinstance(v, list) and v and isinstance(v[0], dict) and "pregunta" in v[0] for x in v))
MAX_SIN_NORMA = 3   # las que hoy no llegan (módulo de finura, terrones de arcilla, columna de confinamiento). Solo baja.


def test_el_banco_no_se_vacia():
    assert len(PREGUNTAS) >= 278


@pytest.mark.parametrize("tema", ["apu_precios", "geopot", "vias", "aquai", "gerencia", "vulnerabilidad_vivienda",
                                  "peru_e030", "ecuador_nec_se_ds"])
def test_aunque_el_parecido_elija_mal_se_busca_en_la_norma(monkeypatch, tema):
    monkeypatch.setattr(contrastivo, "route_motores_contrastivo", lambda q, top_k=1: [(tema, 0.99)])
    fuera = [q for q in PREGUNTAS if (m := r.route_motores_multiples(q)) and "normativa_general" not in m]
    assert len(fuera) <= MAX_SIN_NORMA, f"{len(fuera)} preguntas de la NSR-10 no buscan en la norma: {fuera[:5]}"
