"""motor-topologia (#1195): optimización topológica 2D por SIMP. Estado CANDIDATA, sin endpoint en la API."""
from .simp import Problema, ResultadoSIMP, matriz_rigidez_q4, media_viga_mbb, optimizar

__all__ = ["Problema", "ResultadoSIMP", "matriz_rigidez_q4", "media_viga_mbb", "optimizar"]
