"""
InfracortexEngine — Motor BIM → Física
Empresa: Infracortex | App: StructAI
Unidades: mm, N, MPa
"""
from __future__ import annotations
import math

import ifcopenshell
import ifcopenshell.util.placement
import ifcopenshell.util.unit
import numpy as np
from scipy.linalg import block_diag


class InfracortexEngine:
    """
    Motor central: lee un archivo IFC y extrae la topología matemática
    del nudo (rotación R3, posición global) para pasarla a load_engine.py.

    Traía además una MultidisciplinaryPINN (red neuronal PyTorch) que se
    instanciaba en cada análisis real pero cuyo .forward()/.loss_function()
    nunca se llamaba desde ningún camino de código -- el veredicto real
    de /estructural/analizar-nudo siempre salió 100% de las fórmulas
    clásicas de load_engine.py. Eliminada en la auditoría de seguridad/
    higiene de ingeniería del 2026-08-26 (verificado con grep exhaustivo +
    la suite de tests, que nunca la importaba tampoco) -- no cambia ningún
    resultado que este motor ya entregaba. Ver el commit para la corrección
    completa sobre el ahorro real de RAM: torch NO se libera del proceso
    por esto (sentence-transformers, siempre activo para el RAG, ya lo
    exige como dependencia dura) -- lo que sí se gana es no instalar una
    segunda copia de torch (requirements-estructural.txt) solo para código
    muerto, y dejar de aparentar una capacidad de IA que no existía.
    """

    def __init__(self, ifc_path: str) -> None:
        self.model = ifcopenshell.open(ifc_path)
        self.mm_por_unidad = self._mm_por_unidad_de_longitud()

    def _mm_por_unidad_de_longitud(self) -> float:
        """#770: factor de la unidad de longitud del proyecto IFC (IfcUnitAssignment) a mm. Un IFC en metros da 1000,
        en milímetros 1. Sin unidad de longitud declarada no se adivina: el IFC se rechaza."""
        proyecto = self.model.by_type("IfcProject")
        contexto = proyecto[0].UnitsInContext if proyecto else None
        if contexto is None or not any(getattr(u, "UnitType", None) == "LENGTHUNIT" for u in contexto.Units):
            raise ValueError("el IFC no declara la unidad de longitud del proyecto (IfcUnitAssignment/LENGTHUNIT): "
                             "no se puede convertir la geometría a mm sin suponer la unidad")
        escala_m = ifcopenshell.util.unit.calculate_unit_scale(self.model, "LENGTHUNIT")
        if not (isinstance(escala_m, (int, float)) and math.isfinite(escala_m) and escala_m > 0):
            raise ValueError(f"unidad de longitud del IFC no válida (factor a metros {escala_m!r})")
        return float(escala_m) * 1000.0

    def extraer_topologia_nudo(
        self,
        guid_viga: str,
        guid_columna: str,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Retorna (rotación 3×3 viga, rotación 3×3 columna, posición global del nudo en mm).

        #770: la traslación de la matriz de colocación viene en unidades del proyecto IFC; se convierte a mm con
        `mm_por_unidad`. Las rotaciones son adimensionales y no cambian. La posición es GLOBAL (cota sobre el origen
        del proyecto), no la altura de entrepiso (#771).

        BUG CORREGIDO (2026-07-21): la versión original calculaba la matriz
        de ubicación de la columna pero nunca la asignaba (llamada sin
        guardar el resultado) — una función que por nombre extrae la
        topología del NUDO (viga + columna) en realidad descartaba la
        columna por completo. Mismo bug encontrado y corregido en el
        prototipo original de Infracortex (tubara/IFCOPENSHELL/).
        """
        viga    = self.model.by_guid(guid_viga)
        columna = self.model.by_guid(guid_columna)
        for nombre, e, clase in (("guid_viga", viga, "IfcBeam"), ("guid_columna", columna, "IfcColumn")):
            if not e.is_a(clase):                         # #681: antes un muro o la misma columna pasaban como viga
                raise ValueError(f"{nombre} es un {e.is_a()} y se esperaba un {clase}")
            if e.ObjectPlacement is None:
                raise ValueError(f"{nombre} no tiene ubicación (ObjectPlacement) en el IFC")

        m_viga    = ifcopenshell.util.placement.get_local_placement(viga.ObjectPlacement)
        m_columna = ifcopenshell.util.placement.get_local_placement(columna.ObjectPlacement)

        return m_viga[:3, :3], m_columna[:3, :3], m_viga[:3, 3] * self.mm_por_unidad

    def ensamblar_rigidez_local(self, rotacion_R3: np.ndarray) -> np.ndarray:
        """Matriz de transformación 12×12 (12 GDL del elemento barra)."""
        return block_diag(rotacion_R3, rotacion_R3, rotacion_R3, rotacion_R3)
