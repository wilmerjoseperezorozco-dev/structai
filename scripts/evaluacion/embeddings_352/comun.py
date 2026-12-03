"""Utilidades comunes de la medición #352 (truncamiento a 128 tokens de MiniLM). Todo local: instantánea del índice."""
from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "packages" / "construdata"))
INSTANTANEA = Path(os.environ.get("INDICE_352", r"C:\Users\wilme\dev\structai-deploy\apps\api\datos_indice\indice_rag.npz"))
SALIDA = RAIZ / "data" / "evaluacion" / "embeddings_352"
PRIVADO = Path(os.environ.get("PRIVADO_352", r"C:\Users\wilme\dev\structai\_privado\embeddings_352"))  # textos: no se versionan
SEMILLA = 20261128
CORTE = 600
COLA_MIN = 100  # enmienda 2: la cola debe tener al menos 100 caracteres para escribir una pregunta verificable
N_T = 120


def cargar_indice():
    from indice_local import IndiceLocal
    return IndiceLocal.cargar(INSTANTANEA)
