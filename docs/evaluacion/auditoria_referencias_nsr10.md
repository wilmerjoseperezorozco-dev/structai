# Auditoría de referencias cruzadas y ecuaciones de la NSR-10 (#436)

Preregistro: issue #436 (formulación, categorías e hipótesis fijadas antes de revisar). Fuente: PDF oficial completo
de la NSR-10 en local (`dev/descargas/nsr10`, no versionado). **Aquí no hay texto de la norma:** solo numeral,
página del PDF (índice desde 1, no el folio impreso), clasificación y descripciones propias.

## Cambios de implementación declarados (posteriores al preregistro)

1. **Extracción del PDF:** se usó PyMuPDF (`fitz`) a un índice temporal fuera del repo, no `pdftotext -layout`. Las
   fórmulas ilegibles en el texto se verificaron renderizando la página a imagen.
2. **La categoría (a) se partió en dos**, porque «existe en el PDF» no implica «falta en el corpus»:
   - **(a1)** el encabezado existe en el PDF y su texto **sí está en el corpus**, dentro de un chunk agrupado; el
     resolvedor del grafo solo empareja el numeral propio de cada chunk (o el encabezado no lleva guion). Es un
     defecto del resolvedor, no de la ingesta.
   - **(a2)** el encabezado existe en el PDF y **falta en el corpus** (hueco de ingesta real).
3. **«Las 10 ecuaciones más usadas por los motores»:** `motor_chunks.norma_ref` no sirve para ordenar (cada valor
   aparece una sola vez), así que se tomaron los números de ecuación NSR-10 más citados en `packages/*/src`. Solo
   cuentan etiquetas que en el PDF aparecen como ecuación «(X)» y nunca como «Tabla/Figura X». Con el empate en el
   décimo puesto (6 citas) entran 13.

## Resultado 1: los 82 numerales sin destino (137 aristas)

| Clase | Numerales | Aristas |
|---|---:|---:|
| (a1) existe en el PDF y en el corpus; falla del resolvedor | 73 | 120 |
| (a2) existe en el PDF y falta en el corpus | 1 | 8 |
| (b) otra notación (guion en vez de punto) | 3 | 4 |
| (c) referencia rota de la propia norma | 5 | 5 |
| (d) error de lectura del extractor | 0 | 0 |
| **Total** | **82** | **137** |

- **H1 se confirma:** (c) = 5/82 = 6,1 % < 20 %.
- **H2 se confirma:** 5 referencias rotas verificadas en el PDF oficial.
- (a2) es el Apéndice A-4 (lista de municipios), que el proyecto maneja como tabla de datos aparte.
- 4 aristas tienen `fuente` nula y una arista sale de un chunk de AIS 410-23 guardado en `nsr10_chunks`: se anotan
  como defectos del grafo, no de la norma.

### (c) Referencias rotas de la norma

| Numeral citado | Dónde se cita | Pág. PDF | Por qué no existe | Destino probable (propio) |
|---|---|---:|---|---|
| A.1.9 | H.7.4.5 | 1477 | A.1 termina en A.1.7 | A.2.9 (microzonificación) |
| F.3.10.1.4 | F.3.11.1.2.x y lista de F.3.11.1 | 970, 972 | F.3.10 es inspección | F.3.11.1.4 (variables de precalificación) |
| F.5.19 | F.5.5.2.2 | 1187 | F.5 solo llega a F.5.8 | sin determinar; parece heredado del documento fuente |
| H.6.2.5 | H.5.2.4 | 1464 | H.6.2 solo tiene .1 y .2 | H.5.2.5 (sismo de diseño) |
| H.7.5 | H.7.4.5 | 1477 | H.7 llega a H.7.4 | sin determinar |

### (b) Otra notación

| Escrito en la norma | Equivale a | Dónde | Pág. PDF |
|---|---|---|---:|
| Capítulo C-11 | C.11 | notación de C.2.1 | 307 |
| capítulo H-6 | H.6 (posiblemente H.5, por el tema) | H.8.4 | 1481 |
| capítulo H-9 | H.9 | H.4.6 y H.8.4.3 | 1456, 1484 |

### Tabla completa por numeral

Página: la del encabezado en el PDF; para (c), la de la cita.

| Numeral destino | Clase | Aristas | Pág. PDF |
|---|---|---:|---|
| A-3.2.1 | a1 | 1 | 193 |
| A-3.2.4 | a1 | 1 | 194 |
| A-3.2.9.1 | a1 | 1 | 195 |
| A-3.2.9.2 | a1 | 1 | 195 |
| A-4 | a2 | 8 | 10,11,12 |
| A.1.9 | c | 1 | 1477 |
| A.10.9.4 | a1 | 1 | 152 |
| A.2.2.1 | a1 | 1 | 57 |
| A.2.6.1.1 | a1 | 1 | 69 |
| A.2.9.3.4 | a1 | 1 | 74 |
| A.3.2.4 | a1 | 1 | 85 |
| A.4.3.1 | a1 | 2 | 108 |
| A.6.4.1 | a1 | 1 | 119 |
| B.6.3 | a1 | 1 | 242 |
| B.6.5.11.1 | a1 | 1 | 251 |
| B.6.5.11.2 | a1 | 1 | 251 |
| B.6.5.12.2.1 | a1 | 1 | 252 |
| B.6.5.12.2.4 | a1 | 2 | 253 |
| B.6.5.12.4.4 | a1 | 1 | 255 |
| B.6.5.2 | a1 | 1 | 246 |
| B.6.5.3 | a1 | 1 | 246 |
| B.6.5.4.1 | a1 | 1 | 246 |
| B.6.5.4.2 | a1 | 2 | 247 |
| B.6.5.4.4 | a1 | 1 | 247 |
| B.6.5.6.2 | a1 | 1 | 247 |
| B.6.5.6.3 | a1 | 7 | 247 |
| B.6.5.6.4.1 | a1 | 1 | 248 |
| B.6.5.6.6 | a1 | 1 | 248 |
| B.6.5.7.1 | a1 | 1 | 248 |
| B.6.5.7.2 | a1 | 1 | 249 |
| B.6.5.8.1 | a1 | 1 | 249 |
| B.6.5.8.2 | a1 | 1 | 249 |
| B.6.5.9.1 | a1 | 1 | 250 |
| B.6.5.9.3 | a1 | 2 | 250 |
| B.6.6.2 | a1 | 1 | 257 |
| C-11 | b | 1 | 307,313 |
| D-1 | a1 | 5 | 24,634 |
| F.2.2 | a1 | 2 | 712 |
| F.3.10.1.4 | c | 1 | 970,972 |
| F.3.7.2.6.6 | a1 | 1 | 951 |
| F.3.8.4.5.2 | a1 | 1 | 960 |
| F.4.1.2.1 | a1 | 13 | 986 |
| F.4.1.2.2 | a1 | 1 | 987 |
| F.4.1.2.3 | a1 | 1 | 988 |
| F.4.1.2.3.1 | a1 | 1 | 988 |
| F.4.1.2.3.2 | a1 | 1 | 988 |
| F.4.1.2.4 | a1 | 1 | 990 |
| F.4.1.5 | a1 | 1 | 990 |
| F.4.1.5.1.2 | a1 | 1 | 991 |
| F.4.1.6.1 | a1 | 9 | 991 |
| F.4.1.6.2 | a1 | 4 | 991 |
| F.4.2.1.2 | a1 | 1 | 996 |
| F.4.2.2.2 | a1 | 2 | 998 |
| F.4.2.3.1 | a1 | 1 | 1001 |
| F.4.2.3.2 | a1 | 3 | 1002 |
| F.4.2.5.1 | a1 | 1 | 1006 |
| F.4.2.5.1.1 | a1 | 2 | 1007 |
| F.4.2.5.1.2 | a1 | 1 | 1008 |
| F.4.2.5.2 | a1 | 1 | 1009 |
| F.4.3.3.1.3 | a1 | 2 | 1016 |
| F.4.5.3.3.1 | a1 | 3 | 1070 |
| F.4.7.2.1 | a1 | 2 | 1082 |
| F.4.7.5.5 | a1 | 1 | 1086 |
| F.4.7.5.6.1 | a1 | 2 | 1086 |
| F.4.8.4.2.5 | a1 | 1 | 1101 |
| F.4.8.4.4.1.2.3 | a1 | 1 | 1112 |
| F.4.8.4.4.1.4.1 | a1 | 1 | 1114 |
| F.4.8.4.4.2.1 | a1 | 1 | 1116 |
| F.5.19 | c | 1 | 1187 |
| H-6 | b | 1 | 1445,1481 |
| H-9 | b | 2 | 1448,1449,1456 |
| H.6.2.5 | c | 1 | 1464 |
| H.7.5 | c | 1 | 1477 |
| J.3.4.2 | a1 | 1 | 1544 |
| K.2.1.2 | a1 | 1 | 1565 |
| K.3.18.3.1 | a1 | 1 | 1594 |
| K.3.3.2 | a1 | 1 | 1578 |
| K.3.3.3 | a1 | 1 | 1579 |
| K.3.8.3.6 | a1 | 1 | 1583 |
| K.4.2.4.3 | a1 | 1 | 1599 |
| K.4.2.5.2 | a1 | 1 | 1600 |
| K.4.3.11 | a1 | 1 | 1623 |

## Resultado 2: muestra de control (50 aristas exactas)

50 aristas elegidas con `order by md5(id::text || '-436') limit 50`. **50/50 correctas:** el destino existe y se
cita cerca de la fuente. Tasa de error del extractor: 0/50, límite inferior de Wilson al 95 % de acierto ≈ 92,9 %.

## Resultado 3: 13 ecuaciones de los motores contra el PDF

| Ecuación | Pág. PDF | Motor | Resultado |
|---|---:|---|---|
| B.2.4-1 | 225 | analisis, columnas, incendios | coincide |
| B.2.4-2 | 225 | analisis, columnas, concreto | coincide; los motores omiten Lr/G/Le, T, F y H salvo el muro de contención (simplificación declarada) |
| B.2.4-5 | 225 | analisis, concreto | coincide |
| B.2.4-7 | 225 | analisis, concreto | coincide |
| C.10-2 | 378 | concreto (columna, biaxial) | coincide (0,75, no el 0,80 del ACI) |
| C.13-7 | 430 | concreto (losa en dos direcciones) | coincide; el motor toma q′Du = qDu y ℓ′2 = ℓ2 (declarado) |
| H.4.7-3 | 1457 | pilotes | coincide (α acotado a 1,0) |
| F.4.3.3-7 | 1013 | acero-frio | coincide |
| F.4.3.3-38 | 1019 | acero-frio (distorsional) | **no coincidía: signo invertido**, corregido en este PR |
| F.4.3.3-54 | 1022 | acero-frio | coincide (√ de la suma ≤ 1 es equivalente) |
| F.4.3.3-61 | 1027 | acero-frio | coincide |
| F.4.3.5-4 | 1037 | acero-frio | coincide en el caso uniaxial que implementa el motor |
| F.4.3.5-6 | 1037 | acero-frio | coincide |

**Discrepancia F.4.3.3-38.** El factor β de gradiente de momento del pandeo distorsional en flexión usaba
(1 + M1/M2) con la convención de la norma (M1/M2 > 0 en curvatura sencilla). La página impresa trae (1 − M1/M2).
Con momento uniforme (M1/M2 = +1) el código daba el máximo beneficio (β hasta 1,3) cuando la norma da 1,0: error
del lado inseguro en Fd. Alcance: solo cuando quien llama declara M1/M2; por omisión el motor usa β = 1,0 y ningún
router de la API expone ese parámetro. Corregido en `packages/motor-acero-frio/src/distorsional.py` con prueba.

## Lo que no se hizo

- No se envió nada a la AIS. El borrador de nota técnica se envía **solo si Wilmer lo decide**.
- El resolvedor del grafo sigue sin emparejar numerales dentro de chunks agrupados (73 numerales de (a1)); queda
  como mejora aparte.
- No se cotejó contra el Decreto 1711 de 2021 (#189).
