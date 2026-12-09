# Matriz de vigencia del Título I para los candidatos de #436

**Corte:** 2026-12-09. **Estado:** cotejo documental previo a ingesta; cero escrituras del Título I en este lote. La reparación coordinada se sigue en #639.

Se comparó el PDF consolidado local de la NSR-10 de 2010 (SHA-256 `15303D0EFD8A74A4BDEC2DF545306368D14CDC72B12CFCAFDEC42A9AC24F8FA3`) con el anexo local del [Decreto 945 de 2017](https://dapre.presidencia.gov.co/normativa/normativa/DECRETO%20945%20DEL%2005%20DE%20JUNIO%20DE%202017.pdf) (SHA-256 `CEB82EA761EEBE0D5DBFC986A20E855BD5611F136109E9E2F2331EB0EBC1E946`). Las páginas del anexo citadas aquí son índices de PDF desde 1; su folio interno es tres páginas menor. No se versiona el texto de la norma.

| Numeral candidato | Página NSR-10 PDF | Hallazgo en anexo 945/2017 | Página anexo PDF | Tratamiento antes de Supabase |
|---|---:|---|---:|---|
| I.1.1.1 | 1507 | Se sustituye íntegramente; remite a definiciones ajustadas a Ley 1796 de 2016. | 36 | Extraer solo redacción del anexo, después de revisar el contexto de A.13. |
| I.1.3.1 | 1509 | No aparece como modificación puntual. | — | Cotejar vigencia posterior y coherencia con I.1.2 e I.1.4 antes de usar la redacción base. |
| I.1.4.1 | 1509 | Se sustituye íntegramente la definición del supervisor técnico independiente. | 37 | Extraer solo redacción del anexo; verificar referencias a I.2.1.2. |
| I.1.5.1 | 1509 | Se suprimen I.1.5 e I.1.5.1. | 37 | Registrar supresión en índice; no ingerir texto de 2010 como vigente. |
| I.2.4.5 | 1513 | Se reemplaza dentro de la nueva sección I.2.4; el párrafo cruza páginas del anexo. | 39–40 | Extraer del anexo completo, cotejar la tabla I.2.4-2 y el contexto de I.2.4. |
| I.3.1.1 | 1519 | Se sustituye íntegramente; remite al Apéndice A-5 y a la Ley 400 de 1997. | 40 | Extraer solo redacción del anexo, tras comprobar vigencia del Apéndice A-5. |
| I.3.1.2 | 1519 | Se suprime. | 40 | Registrar supresión en índice; no ingerir texto de 2010 como vigente. |
| I.4.3.2 | 1522 | En el primer párrafo se ordena reemplazar «se recomienda» por «aplica»; no se sustituye toda la sección. | 43 | Reconstruir la sección con el cambio puntual y cotejar visualmente el resto. |
| I.4.3.2.1 | 1522 | No aparece como modificación puntual. | — | Comprobar vigencia posterior de la referencia a especificaciones de 1988 y el contexto de I.4.3.2. |

## Dependencia que impide cargar las siete secciones activas aisladamente

El mismo anexo sustituye o modifica otras partes contiguas: I.1.2; I.2.1.2; literales de I.2.2.1; I.2.4 y tablas I.2.4-1/I.2.4-3; I.3.2; e I.4.3.6–I.4.3.8, entre otras. Antes de añadir los siete candidatos a `nsr10_chunks`, hay que comparar **todo el Título I actualmente ingerido** con el anexo y corregir o marcar los chunks obsoletos. Una sección nueva de 2017 junto a su contexto de 2010 sin advertencia produciría respuestas mixtas.

**Control vivo de Supabase (2026-12-09):** hay 63 chunks cuyo `capitulo` corresponde al Título I. Cinco conservan en su `titulo` «Informe final de supervisión técnica» para I.4.3.8; el anexo 945/2017 la reemplaza por «Certificación Técnica de Ocupación». Entre los 63 textos consultados, ninguno contiene esa denominación nueva y solo uno menciona «supervisión técnica independiente». Son indicadores de desactualización, no un cotejo exhaustivo de los 63 cuerpos. La lista de siete huecos de #436 **no basta** para reparar este título.

## Siguiente lote verificable

1. Inventariar los chunks vivos del Título I por numeral, versión y procedencia; registrar cuáles contradicen el anexo de 2017.
2. Comprobar los anexos posteriores aplicables, incluidos [1711/2021](https://www.minvivienda.gov.co/normativa/decreto-1711-2021), [1401/2023](https://www.minvivienda.gov.co/normativa/decreto-1401-2023) y [1580/2023](https://minvivienda.gov.co/normativa/decreto-1580-2023), antes de declarar la versión actual. Este documento no presupone que alteren estas nueve entradas.
3. Preparar un lote coordinado de reemplazo y prueba de recuperación, con versiones archivadas y sin borrar el corpus histórico. No ejecutar un upsert aislado de los siete candidatos.
