# Archivo: scripts obsoletos

## `load_nsr10.OBSOLETO.py`

Archivado el 2026-08-20 (repaso de backend, issue #8 en GitHub). Leía los
PDFs "RAG+CAG" de `packages/knowledge/_archivo/nsr10-rag-cag-roto/`
(fuente rota, ver el README de esa carpeta) y nunca llegó a ejecutarse por
completo. El pipeline real usado para cargar NSR-10 título por título fue
directo contra los PDF oficiales de Google Drive, con scripts que sí siguen
activos en `scripts/ingesta/nsr10/` (`insert_titulo_d_nucleo.py`,
`insert_titulo_h_i_nucleo.py`, `extract_nsr10_titulo_g.py`,
`ingest_nsr10_titulo_g.py`) — esos NO están archivados porque sí se
ejecutaron y sí cargaron contenido real verificado.

## `ingest_ras2000.OBSOLETO.py` y `extract_ras2000.OBSOLETO.py`

Archivados el 2026-12-22 (#1380, #871). `ingest_ras2000.py` borraba **todo** `motor = 'aquai'` antes de insertar el RAS 2000.
Hoy ese grupo contiene la Resolución 0330 de 2017, que reemplazó al RAS 2000, además de las resoluciones CRA y la NTC 1500: en
el respaldo del 2026-12-22 son 1.377 filas, ninguna del RAS 2000. Ejecutarlo habría cambiado la norma vigente por la anterior.

## `fix_nsr10_titulos_reales.OBSOLETO.py`

Archivado el 2026-12-22 (#1380). Corrección de una sola vez del 2026-07-30, ya aplicada. Escribía al importarse y reetiquetaba
filas de `nsr10_chunks` que después se reemplazaron por el texto oficial.
