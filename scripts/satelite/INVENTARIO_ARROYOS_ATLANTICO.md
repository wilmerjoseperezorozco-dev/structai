# Inventario de microcuencas costeras del Atlántico (#629, F0)

**Descriptivo.** No es una zonificación de amenaza, no reemplaza estudios hidrológicos o hidráulicos y no autoriza obras. Sirve como insumo para las preguntas preregistradas de la épica #629.

## Método

Script `inventario_arroyos_atlantico.py`, que produce `inventario_arroyos_atlantico.json`.

**Pasos de procesamiento:**
1. Recorte de −75,35° a −74,75° de longitud y de 10,55° a 11,12° de latitud.
2. Relleno de depresiones con pysheds.
3. Direcciones de flujo D8.
4. Acumulación del flujo.
5. Cuenca de cada salida a cota ≤ 0,5 m (mar, ciénaga o Magdalena bajo), con área de al menos 2 km².
6. Tiempo de concentración de Kirpich, con la pendiente de la ruta de flujo más larga. Es un índice de respuesta, no un caudal.
7. Nombres: los drenajes con nombre de la cartografía del IGAC 1:25.000 con más celdas dentro de cada microcuenca.

**Fuentes descargadas:**

| Fuente | Detalle | SHA-256 |
|---|---|---|
| DEM: Copernicus DSM GLO-30 | Teselas N10 W075, N11 W075 y N10 W076. La N10 W076 se bajó el 2026-12-08 del bucket público `copernicus-dem-30m` (ETag `12691bd54021fa77e5e7cf0beba97f9d`). | `a937438c…61e65` (N10 W076) |
| Drenajes: IGAC, `carto/carto25000colombia2017` en mapas.igac.gov.co | Capa 22 (drenaje sencillo, 252 tramos) y capa 32 (drenaje doble, 51 polígonos), consultadas solo para el recorte el 2026-12-08 | `69e67ed4…f7e6f2` (capa 22), `8195a0c7…76af` (capa 32) |

OSM (Overpass) no respondió: sus cuatro servidores públicos estaban caídos o saturados.

## Microcuencas (31)

| Id | Drenajes IGAC (los de más celdas) | Salida (lon; lat) | Área (km²) | Longitud de la ruta (km) | Pendiente media (%) | Tc Kirpich (min) | Nota |
|---|---|---|---|---|---|---|---|
| ATL-001 | Arroyo Grande, Arroyo Hondo, Arroyo Mapacitero (Arroyo Bajo Extra) | -74,750; 10,623 | 135,6 | 43,7 | 5,3 | 526 | salida en el borde del recorte |
| ATL-002 | Arroyo Caña, Arroyo Cucambito, Arroyo Juaruco | -74,989; 10,973 | 38,7 | 13,7 | 14,8 | 146 |  |
| ATL-003 | Arroyo León, Arroyo Grande | -74,881; 11,045 | 33,4 | 11,1 | 9,6 | 141 |  |
| ATL-004 | Arroyo Caja, Arroyo Tambo | -75,046; 10,900 | 24,1 | 10,3 | 15,0 | 94 |  |
| ATL-005 | Arroyo Maluco, Arroyo Uvero, Arroyo Las Maravillas | -75,286; 10,707 | 21,5 | 9,9 | 9,2 | 154 |  |
| ATL-006 | Arroyo Las Maravillas, Arroyo Capote | -75,257; 10,708 | 15,2 | 6,9 | 6,8 | 81 |  |
| ATL-007 | Arroyo Grande | -74,956; 10,994 | 14,8 | 6,9 | 12,1 | 72 |  |
| ATL-008 | Arroyo Carreto, Arroyo Piojó | -75,132; 10,857 | 11,2 | 6,8 | 10,4 | 80 |  |
| ATL-009 | Caño Soledad | -74,762; 10,905 | 8,9 | 9,0 | 2,6 | 127 | drena al Magdalena o caños de Barranquilla; red urbana poco fiable (DSM) |
| ATL-010 | Río Magdalena | -74,760; 10,944 | 7,8 | 7,6 | 3,4 | 107 | drena al Magdalena o caños de Barranquilla; red urbana poco fiable (DSM) |
| ATL-011 | Arroyo Arena, Arroyo  Sabana, Arroyo Roberto | -75,218; 10,729 | 7,6 | 7,9 | 3,3 | 155 |  |
| ATL-012 | Arroyo Caracolí | -75,348; 10,680 | 7,5 | 4,4 | 10,3 | 57 |  |
| ATL-013 | Caño  de La Ahuyama | -74,765; 10,967 | 7,3 | 6,6 | 3,5 | 98 | drena al Magdalena o caños de Barranquilla; red urbana poco fiable (DSM) |
| ATL-014 | Arroyo Puente | -75,163; 10,830 | 7,2 | 5,1 | 13,4 | 61 |  |
| ATL-015 | — | -74,823; 11,049 | 7,2 | 6,2 | 6,8 | 160 |  |
| ATL-016 | — | -74,894; 11,040 | 6,7 | 5,1 | 6,5 | 78 |  |
| ATL-017 | Arroyo Grande | -74,750; 10,634 | 6,0 | 5,5 | 2,1 | 132 | salida en el borde del recorte |
| ATL-018 | — | -74,750; 10,678 | 5,8 | 5,6 | 2,4 | 137 | salida en el borde del recorte |
| ATL-028 | Río Magdalena | -74,776; 10,987 | 5,5 | 5,7 | 4,0 | 75 | drena al Magdalena o caños de Barranquilla; red urbana poco fiable (DSM) |
| ATL-019 | Río Magdalena(Brazo El Brazuelo) | -74,787; 11,033 | 5,4 | 3,9 | 5,5 | 102 |  |
| ATL-020 | Arroyo Clemente | -75,219; 10,742 | 4,8 | 7,6 | 4,2 | 95 |  |
| ATL-021 | — | -75,290; 10,705 | 4,4 | 4,6 | 9,6 | 55 |  |
| ATL-023 | Río Magdalena | -74,780; 10,995 | 4,4 | 5,7 | 5,0 | 70 | drena al Magdalena o caños de Barranquilla; red urbana poco fiable (DSM) |
| ATL-022 | Arroyo Calabrisa | -75,228; 10,758 | 4,4 | 4,5 | 5,5 | 87 |  |
| ATL-024 | — | -74,750; 10,681 | 3,9 | 5,6 | 2,7 | 136 | salida en el borde del recorte |
| ATL-025 | Arroyo Puente | -75,170; 10,830 | 3,7 | 3,3 | 7,4 | 51 |  |
| ATL-026 | Arroyo Caimán | -75,033; 10,914 | 2,8 | 3,8 | 11,6 | 31 |  |
| ATL-027 | — | -75,228; 10,760 | 2,5 | 2,6 | 5,0 | 48 |  |
| ATL-029 | — | -74,750; 10,650 | 2,2 | 4,0 | 3,4 | 87 | salida en el borde del recorte |
| ATL-031 | — | -74,762; 10,850 | 2,1 | 4,1 | 1,9 | 78 | drena al Magdalena o caños de Barranquilla; red urbana poco fiable (DSM) |
| ATL-030 | — | -75,113; 10,864 | 2,1 | 2,6 | 8,5 | 31 |  |

## Lectura

- Las microcuencas de la franja costera entre Puerto Colombia, Tubará, Juan de Acosta y Piojó tienen pendientes medias de 9 a 15 % y tiempos de concentración de **30 a 150 min**. Algunos ejemplos: Arroyo Caña/Cucambito (ATL-002), Arroyo Caja/Tambo (ATL-004), Arroyo Carreto/Piojó (ATL-008), Arroyo Caimán (ATL-026).
- Responden en horas o menos. La lluvia diaria (CHIRPS) sirve para auditar eventos pasados; para anticipar uno haría falta lluvia subdiaria (IMERG, pregunta A6 de #629).
- Las microcuencas que drenan al Magdalena dentro de Barranquilla (ATL-009, -010, -013, -019, -023, -028) salen de un modelo de superficie (DSM) que incluye edificios. Su red de drenaje es solo indicativa.

## Limitaciones

- DSM de 30 m: edificios y vegetación elevan la superficie. Tampoco resuelve canales, box culverts ni alcantarillas.
- Umbral de salida en cota 0,5 m. Algunas salidas son tramos del Magdalena y no la costa.
- Las 5 microcuencas marcadas con "salida en el borde del recorte" no son fiables (ATL-001, entre otras).
- Los nombres del IGAC son de 1:25.000, con cobertura parcial y fechas distintas por hoja. "Arroyo Grande" aparece en varias cuencas.
- Kirpich se calibró en cuencas rurales pequeñas. Es un índice, no un tiempo de diseño.
