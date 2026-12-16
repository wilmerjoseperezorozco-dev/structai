# motor-existentes

Evaluación de edificaciones construidas antes de la NSR-10, según el Capítulo A.10 (#549, F1).

- **Entradas declaradas por el ingeniero:** calidad y estado (A.10.2.2), información sobre el diseño original y R de A.3, resistencias existentes y demandas de su análisis.
- **Lo que aplica el motor:** φc·φe (Tabla A.10.4-1), R′ (A.10.4.2.4), E = Fs/R′ (A.10.4.2.8), los índices de sobreesfuerzo y de flexibilidad (A.10.4.3) y los límites según uso y época (A.10.9.2).
- **Salida:** índices y si están dentro del límite. **Nunca** dice que una edificación sea segura o habitable.

Endpoint: `POST /existentes/evaluacion`. Lectura de la norma y pendientes en `docs/investigacion/EXISTENTES_A10_F0_2026-12.md`.
