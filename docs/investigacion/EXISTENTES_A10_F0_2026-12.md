# Edificaciones existentes, NSR-10 A.10: F0 (#549)

Lectura hecha el 2026-12-15 en el PDF oficial local (`dev/descargas/nsr10`, texto extraído). Cada valor que usa el motor cita aquí su numeral. Lo que no se pudo leer sin ambigüedad queda marcado como **NO CARGADO** y lo declara el ingeniero.

## Lo que el motor aplica (F1, `packages/motor-existentes`)

| Numeral | Contenido leído | Uso en el motor |
|---|---|---|
| A.10.2.2.1 | Calidad del diseño y la construcción originales: buena, regular o mala, cualitativa | Entrada declarada |
| A.10.2.2.2 | Estado actual: bueno, regular o malo | Entrada declarada |
| Tabla A.10.4-1 | φc, φe = 1,0 · 0,8 · 0,6 (buena · regular · mala) | `norma.PHI_*` |
| Ec. A.10-1 | Nef = φc · φe · Nex | Resistencia efectiva |
| A.10.4.2.4 | R′: (a) información buena → criterio del ingeniero, interpolando valores de A.3; (b) incompleta → criterio, ≤ R de A.3; (c) ninguna → ¾ del R de A.3, no necesita ser < 1; (d) mampostería no reforzada → 1 | `r_prima()` |
| A.10.4.2.8 | E = Fs / R′ en las combinaciones de B.2 | Su = no sísmica + Fs/R′ |
| A.10.4.3.1–.2 | Índice de sobreesfuerzo = solicitación equivalente / resistencia efectiva; el de la estructura es el mayor entre los elementos que pueden poner en peligro la estabilidad general | Máximo entre filas `critico_estabilidad` |
| A.10.4.3.5 | Índice de flexibilidad = deriva (o deflexión) calculada / permitida, por piso; el de la estructura es el mayor, para derivas y para deflexiones verticales | Dos índices |
| A.10.9.2.1 | Grupos III y IV, de cualquier época: nivel equivalente a nueva, IS e IF < 1 | `criterio_a10_9` |
| A.10.9.2.2 | NSR-98 (después del 19-feb-1998): equivalente a nueva, IS e IF < 1 | |
| A.10.9.2.3 | Decreto 1400 (1-dic-1984 a 19-feb-1998): (a) equivalente a nueva con IF ≤ 1,5 «sin exceder» e IS ≤ 1; (b) seguridad limitada con IS e IF < 1 y memorial notarial | |
| A.10.9.2.4 | Antes del 1-dic-1984: como mínimo seguridad limitada, IS e IF < 1, memorial notarial | |
| A.10.9.2.5 | Patrimonio histórico (no III ni IV): nivel menor con justificación y memorial conjunto | No se evalúa: resultado `None` |

**Interpretaciones declaradas:**
1. «Menores que la unidad» se aplica como desigualdad estricta. «Sin exceder 1,5» y «no puede exceder la unidad» se aplican como ≤.
2. El día exacto de cada cambio de época no queda cubierto por ninguno de los dos textos. Se toma el 1-dic-1984 como Decreto 1400, porque esa es su fecha de vigencia, y el 19-feb-1998 como NSR-98.
3. Una edificación con fecha igual o posterior al 15-dic-2010 (vigencia de la NSR-10, Decreto 926 de 2010) no se evalúa con A.10.

## NO CARGADO (lo declara el ingeniero)

- **Ae de seguridad limitada** (A.10.3, Tabla A.10.3-2 y Apéndice A-4). En el texto extraído, la tabla de capitales sale con nombres y valores desalineados, así que no es confiable para cablearla. El ingeniero calcula Fs con su Ae.
- **Metodologías alternas** de A.10.4.4 (ASCE 31-03, ATC-40, FEMA 178).

## Inventario para F2–F6

| Pieza | Para qué |
|---|---|
| `motor-analisis` (modelo 3D, FHE, modal) | F2: calcular Fs y derivas en el motor en vez de recibirlas |
| `motor-concreto` / `motor-columnas` | Nex de vigas y columnas con los modelos del Título C (A.10.4.3.3) |
| `motor-vulnerabilidad-vivienda` | Lista de chequeo que puede alimentar la calificación cualitativa (sin reemplazar al ingeniero) |
| #437 (cohortes por época de código) | F5: parque sintético por época |
| #388 y #528 (escombros y costos) | F5: demoler frente a reforzar |

## Validación

**Pendiente.** No hay todavía un caso con números publicados y su cita; las pruebas son cuentas a mano de la norma. Hasta tener un ejemplo publicado (un informe de vulnerabilidad con sus índices o un ejemplo de texto), los resultados de F1 son **HIPÓTESIS** de implementación. Candidatos: memorias de reforzamiento públicas de edificaciones oficiales (SECOP, con la regla de solo `_privado`) o ejemplos de cursos de la AIS.

## Preregistro de F1

- **Predicción:** con φc = 0,8, φe = 1, R′ = 4, Su = 60 + 200/4 = 110 y Nex = 150, el IS es 110/120 = 0,917.
- **Propiedades:** IS decrece al subir R′; Nef es proporcional a φc·φe.
- **Fronteras:** en el Decreto 1400 con nivel equivalente a nueva, IF = 1,5 está dentro del límite; en NSR-98, IF = 1,0 está fuera.
- Todo esto está en `packages/motor-existentes/tests`.
