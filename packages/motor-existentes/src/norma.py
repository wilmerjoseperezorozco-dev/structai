"""Valores de la NSR-10, Capítulo A.10, leídos en el PDF oficial (dev/descargas/nsr10) el 2026-12-15 (#549 F0).

Cada constante cita su numeral. Lo que no se pudo leer sin ambigüedad NO está aquí: el Ae de seguridad limitada
(Tabla A.10.3-2 y Apéndice A-4) lo declara el ingeniero, porque la extracción del texto desalinea ciudades y valores.
"""
from __future__ import annotations

from datetime import date

# Tabla A.10.4-1: φc (calidad del diseño y la construcción) y φe (estado), A.10.2.2.1 y A.10.2.2.2
PHI_CALIDAD = {"buena": 1.0, "regular": 0.8, "mala": 0.6}
PHI_ESTADO = {"bueno": 1.0, "regular": 0.8, "malo": 0.6}

# A.10.4.2.4 (c): sin ninguna información se permite R′ = 3/4 del R de A.3; no necesita ser menor que 1
FRACCION_R_SIN_INFORMACION = 0.75
R_MINIMO_SIN_INFORMACION = 1.0
# A.10.4.2.4 (d): mampostería no reforzada → R′ = 1
R_MAMPOSTERIA_NO_REFORZADA = 1.0

# Épocas de A.10.9.2. Fechas del texto:
#   A.10.9.2.4: antes del 1 de diciembre de 1984, «fecha en que entró en vigencia el Decreto 1400 de 1984».
#   A.10.9.2.3: después del 1 de diciembre de 1984 y antes del 19 de febrero de 1998 (Decreto 1400).
#   A.10.9.2.2: con posterioridad al 19 de febrero de 1998 (NSR-98).
INICIO_DECRETO_1400 = date(1984, 12, 1)
INICIO_NSR98 = date(1998, 2, 19)
# Decreto 926 de 2010: NSR-10 vigente desde el 15 de diciembre de 2010. El Capítulo A.10 es para edificaciones
# construidas ANTES de esa versión (título del capítulo).
INICIO_NSR10 = date(2010, 12, 15)

# A.10.9.2.3 (a): Decreto 1400 con nivel equivalente a nueva: índice de flexibilidad hasta 1,5 «sin exceder»
IF_MAX_DECRETO_1400_NUEVA = 1.5

REFERENCIA = ("NSR-10 Capítulo A.10: A.10.2.2 (calidad y estado), A.10.4.2.4 (R′), A.10.4.2.8 (E = Fs/R′), A.10.4.3 "
              "(índices de sobreesfuerzo y flexibilidad, Tabla A.10.4-1, Ec. A.10-1) y A.10.9.2 (requisitos según uso y "
              "época)")
