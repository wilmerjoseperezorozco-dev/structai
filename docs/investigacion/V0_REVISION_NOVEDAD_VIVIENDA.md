# V0: ¿alguien ya combinó InSAR, vivienda informal y priorización?

**Revisión de novedad, 28 de noviembre de 2026.** Issue #377, épica #376. El protocolo se publicó en el issue **antes** de correr cualquier búsqueda y no cambió después.

## Pregunta

¿Existe trabajo publicado que combine los tres bloques?

| Bloque | Qué cubre |
|---|---|
| **A** | Deformación del terreno medida por satélite (InSAR) o subsidencia |
| **B** | Vivienda autoconstruida, informal o no ingenieril |
| **C** | Priorización de intervenciones con recursos limitados (reforzamiento, presupuesto, optimización) |

## Método

- **Base principal:** OpenAlex (API abierta, CC0). Se buscó en título y resumen, hasta el 2026-11-28.
- **Búsqueda secundaria:** dos búsquedas web para literatura gris.
- **Tamizaje:** por título y resumen. Los candidatos más cercanos se revisaron con el resumen completo de OpenAlex.
- **Cadenas:** las del issue #377, en inglés y en español. El script y los resultados crudos quedaron en el directorio temporal de la sesión; las cadenas exactas están abajo para reproducirlas.

```text
A = (InSAR OR "interferometric synthetic aperture radar" OR "ground deformation" OR "land subsidence" OR "persistent scatterer" OR SBAS)
B = ("informal settlement" OR "informal settlements" OR "informal housing" OR "self-built" OR "non-engineered" OR "informal construction" OR slum OR slums)
C = (prioritization OR prioritisation OR retrofit OR retrofitting OR "resource allocation" OR budget OR optimization OR "decision support")
Español: A = (InSAR OR subsidencia OR "deformación del terreno" OR "interferometría radar")
         B = ("vivienda informal" OR autoconstrucción OR "asentamientos informales" OR "vivienda autoconstruida" OR "asentamiento informal")
         C = (priorización OR reforzamiento OR presupuesto OR optimización OR "toma de decisiones")
```

## Conteos (OpenAlex)

| Combinación | Trabajos |
|---|---:|
| A ∧ B ∧ C (inglés) | 4 |
| A ∧ B (inglés) | 44 |
| A ∧ C (inglés) | 4.477 |
| B ∧ C (inglés) | 3.455 |
| A ∧ B ∧ C (español) | 0 |
| A ∧ B (español) | 1 |

Los pares A ∧ C y B ∧ C son campos grandes y maduros por separado. La intersección de los tres casi no existe.

## Tamizaje de los cuatro resultados ABC

| Trabajo | ¿Cumple A, B y C de verdad? | Por qué |
|---|---|---|
| XAI para susceptibilidad a la subsidencia ([Teadva 2025](https://doi.org/10.1016/j.teadva.2025.200129)) | No: A, y B solo como variable | Mapa de susceptibilidad; los asentamientos informales entran como factor. No prioriza intervenciones. |
| Riesgo compuesto por inundación de marea, Jakarta ([Calamity 2026](https://doi.org/10.61511/calamity.v4i1.2026.3759)) | Parcial: C sí, B como indicador, A solo de contexto | Prioriza adaptación por barrio, pero la amenaza es inundación y la subsidencia no se mide con InSAR. |
| Vulnerabilidad al ascenso del mar en megaciudades ([Zenodo 2023](https://doi.org/10.5281/zenodo.22801060)) | Parcial: A y B sí, C no | Usa subsidencia satelital y extensión de asentamientos informales en un índice. No asigna recursos. |
| Detección de anomalías en pavimentos ([2026](https://doi.org/10.19678/j.issn.1000-3428.0070182)) | No | Falso positivo de la búsqueda. |

**Ningún resultado de OpenAlex cumple los tres bloques.**

## Los trabajos más cercanos

| Trabajo | Bloques | Qué hace | Qué le falta respecto a la propuesta |
|---|---|---|---|
| **Medellín, InSAR y daño estructural** (*Landslides* 2026, doi 10.1007/s10346-026-02758-1, leído a través de la [reseña de EGU](https://eos.org/thelandslideblog/the-landslide-drivers-of-structural-damage-in-medellin-colombia)) | A ∧ B, y C como tamizaje | Las zonas de deformación (Doce de Octubre, Manrique, Villa Hermosa) coinciden con alta densidad de reportes de daño. Según la reseña, el daño **no** se explica por el tipo de construcción. | No asigna presupuesto ni opciones de intervención. **Es el trabajo más cercano y está en Colombia.** Hay que leer el artículo completo. |
| Mapas de daño potencial desde PSI ([Granada, RSE 2022](https://digibug.ugr.es/handle/10481/92226)) | A, y C como tamizaje | Pasa de la deformación a un mapa de daño potencial, validado con ROC contra levantamientos de campo. | No es vivienda informal ni hay presupuesto. |
| Ilhéus, Brasil, SBAS y estabilidad de taludes ([COBRAMSEG 2026](https://doi.org/10.47094/cobramseg2026.2/32)) | A ∧ B | Riesgo geotécnico predictivo en zonas con asentamientos informales. | No hay priorización con costos. |
| Durrës, Albania, PSI Sentinel-1 ([IJITIS 2019](https://doi.org/10.15157/ijitis.2019.2.4.297-306)) | A ∧ B | Subsidencia de hasta −30 mm/año donde hubo urbanización informal. | Solo detecta; no evalúa vivienda ni prioriza. |
| Palembang, susceptibilidad en asentamientos precarios con AHP ([JETS 2022](https://doi.org/10.5614/j.eng.technol.sci.2022.54.1.4)) | A (susceptibilidad), B, y C como análisis multicriterio | Mapa de susceptibilidad en un asentamiento precario. | No usa InSAR ni intervenciones con costo. |
| Membrillal, Cartagena, diapirismo de lodo ([Applied Sciences 2026](https://doi.org/10.3390/app16052194)) | B, y A con imágenes temporales | 240 viviendas encuestadas; el daño estructural se correlaciona con la cercanía a los conos (ρ = 0,61–0,87). **Caribe colombiano.** | No se sabe si usa InSAR, y no prioriza con presupuesto. |
| Twin-ER, gemelo digital de riesgo sísmico ([EGU 2026](https://doi.org/10.5194/egusphere-egu26-20253)) | A, más exposición | Integra InSAR y GNSS en la amenaza, y catastro con aprendizaje automático en la exposición. | No es vivienda informal ni hay presupuesto. |
| Literatura de priorización de reforzamiento (ver `VIVIENDA_PRIORIZACION_2026-11.md` §1) | C, y B parcial | Mochila con presupuesto; equidad. | Sin InSAR ni vivienda autoconstruida latinoamericana. |

## Decisión (según el punto 5 del protocolo)

**0 trabajos ABC, con trabajos AB y AC muy cercanos.** Lo que se puede decir es:

> *No encontramos, con esta estrategia, un trabajo que combine deformación medida por InSAR, vivienda autoconstruida y priorización de intervenciones con presupuesto. Los más cercanos son el estudio de Medellín (2026), que vincula deformación InSAR con daño estructural en barrios de ladera sin asignar recursos, y la literatura de optimización de carteras de reforzamiento, que no usa deformación medida.*

**No se puede decir** «primero en el mundo».

## Qué cambia en el plan

1. **El estudio de Medellín pasa a ser la referencia principal.** Es colombiano, reciente y hace la mitad del trabajo. Antes de la V1 hay que leer el artículo completo (si es de acceso abierto) y ver si su criterio de daño sirve para calibrar la V3.
2. **El aporte propio se acota a lo que falta:**
   - pasar de «dónde hay daño» a «qué intervención, dónde y con cuánto presupuesto» (V1);
   - hacerlo sobre arcillas marinas del Caribe (V3 y V4), un ambiente distinto del de Medellín.
3. **Membrillal** muestra que hay grupos en el Caribe colombiano trabajando en daño de vivienda por procesos lentos del terreno. Es un posible aliado o una comparación natural.
4. El hallazgo de Medellín, según el cual **el tipo de construcción no explica el daño**, es una advertencia directa para la V1. Si la vulnerabilidad por tipología no explica el daño, una priorización basada solo en tipología puede equivocarse. La V3 tiene que medir eso, no suponerlo.

## Limitaciones

- **Un solo revisor (Claude) y una base principal.** Wilmer revisa la lista antes de cerrar el issue.
- **OpenAlex no indexa todo,** sobre todo actas regionales y tesis en español. Por eso el conteo en español es bajo.
- **El estudio de Medellín se leyó a través de una reseña,** no del artículo original.
- **Las cadenas en inglés favorecen la literatura del sudeste asiático** («slum», «informal settlement»). Los términos latinoamericanos («barrio de ladera», «invasión», «tugurio») no se incluyeron. Quedan como búsqueda complementaria, fuera del protocolo, si se quiere ampliar.
