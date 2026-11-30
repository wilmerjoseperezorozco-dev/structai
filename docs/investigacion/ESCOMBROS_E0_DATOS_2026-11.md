# E0 escombros: costos, coeficientes y metas (#389)

Rama de escombros del terremoto del 10 de agosto de 2026 (#388, épica #376). Fecha: 2026-11-29.

**Criterio de cierre del #389:** cada dato lleva su fuente o queda declarado «no encontrado». Con eso se responde, con números, si demoler cuesta más que construir.

Leyenda:
- **Verificado:** leído en la fuente primaria.
- **Secundario:** cifra citada por una revisión; el estudio original no se leyó.
- **No encontrado:** se buscó y no apareció una cifra publicada.

## 1. Costos por m³ en las zonas afectadas

### 1.1 Demolición y transporte: INVIAS 2026-1 (verificado)

Fuente: INVIAS, *Análisis de Precios Unitarios Regionalizados de Referencia*, periodo 2026-1, en [invias.gov.co](https://www.invias.gov.co/publicaciones/4149/analisis-de-precios-unitarios-apu-regionalizados-de-referencia/). Los valores se leyeron de las tablas de StructAI que ingieren esos APU. El detalle de las 24 provincias está en [`data/escombros/e0_costos_invias_2026_1.json`](../../data/escombros/e0_costos_invias_2026_1.json).

| Ítem INVIAS | Unidad | Rango en Valle, Risaralda, Quindío, Caldas y Chocó (costo directo, COP) |
|---|---|---|
| 201.5 Demolición de edificaciones, elemento a elemento y mecanizada, con cimientos | m³ | 81.876 – 154.786 |
| 201.7 Demolición controlada y mecanizada de estructuras de concreto reforzado | m³ | 166.022 – 249.471 |
| T0010032 Transporte de materiales de demolición y RCD | m³·km | 975 – 1.870 |
| T0100037 Transporte de materiales RCD | t·km | 972 – 1.730 |

Límites de estos precios:
- Son **costo directo**, sin AIU ni IVA.
- Son precios de obra vial **convencional**. No cubren la demolición de alto riesgo después del sismo (edificio con colapso parcial, apuntalamiento, demolición selectiva desde arriba).
- No se verificó si el m³ de medida es en sitio o suelto (lo define la especificación INVIAS Art. 201).
- Tampoco se verificó a qué provincia INVIAS pertenece cada capital; por eso se da el rango departamental.

### 1.2 Lo que el INVIAS no cubre

| Concepto | Estado | Lo más cercano |
|---|---|---|
| Disposición en escombrera (COP/m³), en Cali, Pereira, Armenia, Manizales y Quibdó | **No encontrado** | La Alcaldía de Cali dice que recoger y transportar 1 m³ cuesta «alrededor de $50.000». La página tiene más de 3 años y esa cifra no es de disposición. También dice que los sitios de disposición final autorizados están en Candelaria, Puerto Tejada y Palmira ([cali.gov.co](https://www.cali.gov.co/serviciospublicos/publicaciones/178524/aprende-como-disponer-adecuadamente-tus-escombros/)). |
| Demolición de alto riesgo (COP/m³) | **No encontrado** | Cali tiene 105 demoliciones aprobadas y 25 ejecutadas al 2026-11-25 ([boletín de la Alcaldía](https://www.cali.gov.co/boletines/publicaciones/195675/asi-avanza-en-cali-la-demolicion-de-edificaciones-afectadas-por-el-terremoto-del-10-de-agosto/)), pero sin costos. Los contratos de esas demoliciones en SECOP son la fuente a revisar, en agregado y con seudónimos (regla vigente). |
| Gestión de asbesto (retiro, transporte, celda de seguridad) | **No encontrado** | Los gestores autorizados no publican tarifas ([Gestam](https://gestam.com.co/gestion-integral-de-asbesto/), [TWM](https://twm.com.co/gestion-segura-de-asbesto/)). El único manejo autorizado es la disposición en celda de seguridad, según MinAmbiente ([Informe RESPEL 2022](https://quimicos.minambiente.gov.co/wp-content/uploads/2024/09/Informe-Respel_2022-2.pdf)). |
| Trituración fija o móvil (COP/t) | **No encontrado** (actual) | Un estudio de Boyacá de 2022 da trituración de $7.000/m³ en la producción de arena ([UPB](https://repository.upb.edu.co/server/api/core/bitstreams/9ce6b45a-24e8-48b7-8831-434800912192/content)). La UPME estima la inversión de una planta móvil de 440 t/h ([UPME](https://bdigital.upme.gov.co/bitstream/handle/001/1435/Entregable%204_S%C3%ADntesis.pdf?isAllowed=y&sequence=4)). Ninguno de los dos da un costo por tonelada vigente. |

## 2. Coeficientes de generación de escombros

No apareció ningún estudio colombiano de **demolición** por tipología. Los índices colombianos publicados son de **construcción** nueva, y varían más de diez veces entre ciudades:

| Fuente | Tipo | Valor | Estado |
|---|---|---|---|
| Villavicencio ([ResearchGate](https://www.researchgate.net/publication/324686282_ESTIMACION_DE_GENERACION_Y_COMPOSICION_DE_RESIDUOS_DE_CONSTRUCCION_EN_LA_CIUDAD_DE_VILLAVICENCIO)) | construcción residencial | 0,144 m³/m² | secundario |
| Sincelejo ([Dialnet](https://dialnet.unirioja.es/descarga/articulo/9423084.pdf)) | construcción de vivienda | 0,014 – 0,017 m³/m² | secundario |
| Barrancabermeja ([UNAD](https://repository.unad.edu.co/handle/10596/42660)) | escombrera municipal | 0,219 m³/m² | secundario |
| Valle de Aburrá, según una revisión ([Pascual Bravo](https://revistas.pascualbravo.edu.co/index.php/cintex/article/download/52/54)) | vivienda | ~1,35 m³/m² | secundario |

Para **demolición**, solo hay valores internacionales:

| Tipología | Peso (kg/m² construido) | Volumen (m³/m²) | Fuente | Estado |
|---|---|---|---|---|
| Mampostería portante | 302 – 664 | 0,126 de concreto + 0,617 de mampostería | Revisión que cita un estudio global; caso de Chennai ([ScienceDirect](https://www.sciencedirect.com/topics/earth-and-planetary-sciences/demolition-waste)) | secundario |
| Pórticos de concreto reforzado | 805 – 1.371 | 0,281 de concreto + 0,280 de mampostería | ídem | secundario |
| Madera | 195 – 725 | — | ídem | secundario |
| Bahareque | **No encontrado** | — | — | — |
| Mampostería confinada vs. no confinada | **No encontrado** (no se separan en la literatura leída) | — | — | — |

## 3. Composición y asbesto

- **Composición:** las revisiones dan rangos muy amplios: concreto 12–40 %, mampostería 8–54 %, madera 2–4 % y metal 0,2–8 % ([ScienceDirect](https://www.sciencedirect.com/topics/earth-and-planetary-sciences/demolition-waste)). Son secundarios y de otros países. **No se encontró una composición colombiana por tipología.**
- **Asbesto: Ley 1968 de 2019** ([SUIN-Juriscol](https://www.suin-juriscol.gov.co/viewDocument.asp?ruta=Leyes/30036642), verificado en resúmenes oficiales).
  - Prohíbe producir, comercializar e importar asbesto y sus productos desde el **1 de enero de 2021**.
  - **No** obliga a retirar el asbesto ya instalado en una fecha fija; la sustitución queda a una política pública.
  - **Edad de probable presencia:** no se encontró un estudio que la fije. Como regla operativa no verificada, todo elemento de fibrocemento instalado antes de 2021 se trata como sospechoso hasta muestrearlo.

## 4. Res. 0472 de 2017, modificada por la Res. 1257 de 2021 (verificado)

Fuente: el texto compilado en el gestor normativo de la CRA ([Res. 1257](https://normas.cra.gov.co/gestor/docs/resolucion_minambienteds_1257_2021.htm), [Res. 0472](https://normas.cra.gov.co/gestor/docs/resolucion_minambienteds_0472_2017.htm)). La Res. 1257 se publicó en el Diario Oficial 51.867 del 23 de noviembre de 2021.

**Metas de aprovechamiento para grandes generadores (art. 19).** Se miden en porcentaje **en peso del total de RCD generado en la obra**, en el año en que termina el proyecto, sin contar los productos de excavación.

| Fecha de cumplimiento | Municipio de categoría especial | Categorías 1, 2 y 3 | Categorías 4, 5 y 6 |
|---|---|---|---|
| 1 de enero de 2023 | 25 % | 15 % | 5 % |
| 1 de enero de 2026 | 50 % | 30 % | 20 % |
| 1 de enero de 2030 | 75 % | 60 % | 40 % |

- Si la obra abarca municipios de categorías distintas, se aplica la meta más exigente.
- Si no hay báscula, el peso se calcula con las densidades de la Tabla B.3.2-1 de la NSR-10.
- **Gran generador:** obra con licencia de construcción en cualquier modalidad (o licencia ambiental) y **≥ 2.000 m²** construidos. La norma no nombra la demolición de forma explícita. Que la licencia de demolición cuente como una modalidad (Decreto 1077 de 2015) no se verificó.
- Los RCD contaminados con residuos peligrosos siguen la norma especial, y está prohibido mezclarlos con RCD aprovechables (art. 20).
- **Por verificar:** la categoría 2026 de cada municipio afectado (Contaduría General). De eso depende si la meta es del 50 % o del 30 %.

## 5. Precios de venta de chatarra y de agregado reciclado

| Producto | Estado | Lo más cercano |
|---|---|---|
| Chatarra de acero (COP/kg) | **No encontrado** (actual) | Una cifra de ~$300/kg de 2017 ([El Heraldo](https://www.elheraldo.co/barranquilla/2017/11/05/la-costa-caribe-mayor-productora-de-chatarra-del-pais-419610/)). La exportación de chatarra tiene cupo regulado en 2026 ([VUCE](https://www.vuce.gov.co/vuce/media/docs/2025/Docs/PUBLICACION-CHATARRA-2026.pdf)). |
| Agregado reciclado | Parcial y antiguo | Grava reciclada a $67.300 frente a $90.000 la natural (estudio técnico-económico, sin fecha clara) ([ResearchGate](https://www.researchgate.net/publication/330661099_Analisis_tecnico-economico_del_uso_de_concreto_reciclado_y_el_concreto_convencional_en_Colombia)). Arena RCD a $20.380/m³ en Boyacá, en 2022 ([UPB](https://repository.upb.edu.co/server/api/core/bitstreams/9ce6b45a-24e8-48b7-8831-434800912192/content)). |

## 6. ¿Demoler cuesta más que construir?

**Con los datos encontrados, la respuesta es no para la demolición convencional. Para la demolición de alto riesgo con asbesto no se puede responder todavía, porque faltan justo esos costos.**

Cálculo por m² construido: costo directo, con distancia de transporte de 20 a 40 km (Cali dispone en Candelaria, Puerto Tejada y Palmira).
- **Volumen demolido:** Chennai, 0,743 m³/m² para mampostería y 0,560 m³/m² para concreto reforzado (secundario).
- **Peso transportado:** 0,30–0,66 t/m² para mampostería y 0,81–1,37 t/m² para concreto reforzado (secundario).
- **Precios:** INVIAS 2026-1, sección 1.1.

| Tipología | Demolición (COP/m²) | Transporte (COP/m²) | Total sin disposición (COP/m²) |
|---|---|---|---|
| Mampostería portante | 0,743 × 81.876–154.786 = 61.000 – 115.000 | 0,30–0,66 t × 20–40 km × 972–1.730 = 5.800 – 45.700 | **≈ 67.000 – 161.000** |
| Concreto reforzado | 0,560 × 166.022–249.471 = 93.000 – 140.000 | 0,81–1,37 t × 20–40 km × 972–1.730 = 15.700 – 94.800 | **≈ 109.000 – 235.000** |

- **Construcción nueva:** 1,8 a 7 millones COP/m² según la tipología ([vivienda.com.co](https://vivienda.com.co/precio-metro-cuadrado-construccion-colombia-2026/)). Es una fuente comercial y débil; el DANE publica el ICOCED como índice, no en COP/m².
- **Comparación:** aun en el peor caso (235.000 contra 1,8 millones), demoler y transportar es del orden del **13 %** de construir.
- **Condición para que «demoler cuesta más» sea cierto:** la disposición, el alto riesgo y el asbesto tendrían que sumar más de **≈ 1,6 millones COP por m² construido**. Ninguna cifra encontrada permite afirmarlo ni descartarlo.

**Lo que se puede afirmar:** la afirmación de los profesionales queda **no confirmada**. Para medirla falta conseguir:
1. el costo real de las demoliciones post-sismo en Cali (SECOP, en agregado);
2. las tarifas de escombrera de cada ciudad;
3. tarifas de celda de seguridad para asbesto.

## 7. Siguientes pasos

1. **SECOP:** contratos de demolición post-sismo en Cali, Pereira, Armenia y Manizales desde 2026-08-10. Con proveedores seudonimizados con HMAC y solo agregados.
2. **Tarifas de escombrera:** pedirlas a las secretarías de ambiente o a los gestores autorizados. Las que lleguen de colegas van a `_privado/`.
3. **Categoría 2026** de cada municipio afectado, para fijar su meta de la Res. 1257.
4. **E1 (#390)** puede empezar con estos rangos como entradas declaradas por el usuario, sin valores por defecto inventados.

## 8. E0b: contratos públicos post-sismo en SECOP II (#397)

Consulta del 2026-11-29 a SECOP II, contratos electrónicos (`jbjy-vk9h`, datos abiertos).
- **Filtro:** firmados desde el 2026-08-10, entidades de Valle del Cauca, Risaralda, Quindío, Caldas y Chocó, y un objeto que mencione demolición, escombros, RCD o residuos de construcción.
- **Script:** `scripts/secop/demoliciones_post_sismo.py`. Salida en `data/escombros/e0b_secop_demoliciones.json`.
- **Privacidad:** se piden solo columnas de la entidad y del contrato, nunca nombre ni documento del proveedor. El objeto del contrato queda en la caché local y no se publica, porque puede nombrar direcciones o propietarios.

### 8.1 Qué se contrató

**89 contratos por ≈ 79.200 millones COP.** 65 objetos mencionan el sismo, la calamidad o la urgencia manifiesta. 78 son contratación directa y 85 son de entidades territoriales.

| Actividad (regla por palabras del objeto) | Contratos | Valor (miles de millones COP) | Mediana (millones COP) |
|---|---|---|---|
| Demolición (con o sin manejo del RCD) | 28 | 27,9 | 324 |
| Alquiler de maquinaria (lo dice el inicio del objeto) | 18 | 26,7 | 758 |
| Recolección, transporte y disposición de RCD | 22 | 14,0 | 175 |
| Menciona aprovechamiento, separación o transformación | 3 | 7,3 | 1.075 |
| Apoyo profesional, peritajes e interventoría | 7 | 0,5 | 17 |
| No relacionado (combustible, vallas, reductores, predio) | 11 | 2,9 | 50 |

Las reglas están en el JSON (`reglas_actividad`) y son aproximadas.
- **Aprovechamiento:** de los 3 contratos, solo dos de Cali apuntan a aprovechar el RCD, y uno de ellos es un convenio sin erogación. El tercero es transporte «a disposición final **o** a plantas de aprovechamiento».
- **Punto limpio:** la compra de un predio para un punto limpio de RCD (Pradera) cayó en «no relacionado».

| Departamento | Contratos | Valor (miles de millones COP) |
|---|---|---|
| Valle del Cauca | 33 | 31,5 |
| Risaralda | 17 | 25,9 |
| Caldas | 23 | 16,8 |
| Quindío | 14 | 3,4 |
| Chocó | 2 | 1,6 |

### 8.2 Lo que SECOP no dice

- **Ningún objeto declara m², m³ ni toneladas.** No se puede calcular un costo por m² demolido con los datos abiertos, así que el umbral de la sección 6 (≈ 1,6 millones COP/m²) sigue sin poder medirse.
  - 9 contratos son por monto agotable o precios unitarios: sus precios unitarios están en los documentos del proceso (anexos en SECOP II), no en el dataset.
  - El valor de un contrato también mezcla demolición con obra nueva o reparación (3 objetos), y la maquinaria se paga por hora.
- **Ningún objeto menciona asbesto, fibrocemento ni Eternit.** Eso no prueba que no se maneje (puede estar en las especificaciones), pero en el objeto contractual no aparece. Muchas de las edificaciones demolidas son anteriores a 2021.
- **Tarifas de escombrera:** no aparecen como contrato propio. Van incluidas en «disposición final».

### 8.3 ¿Alguien lleva este control?

- **Control fiscal:** la contratación por urgencia manifiesta va por ley a control fiscal inmediato (art. 43 de la Ley 80 de 1993, art. 66 de la Ley 1523 de 2012).
- **Control ciudadano:** hay un tablero ciudadano abierto de la contratación de urgencia del sismo en Cali y el Valle, sobre los mismos datos de SECOP II ([repositorio](https://github.com/jlzmontenegro/contratacion-urgencia-manifiesta-valle)). Es de transparencia (montos, entidades, modificaciones) y solo cubre el Valle. No trae licencia, así que no se reutiliza su código.
- **Lo que no encontré publicado:** la lectura técnica del manejo del escombro en los cinco departamentos, es decir:
  - cuánto va a demolición, a disposición y a aprovechamiento, frente a las metas de la Res. 1257;
  - si los contratos prevén el asbesto;
  - cuánto cuesta el m² demolido.

  Esa es la parte que aporta este trabajo. «No encontré» no equivale a «no existe».

### 8.4 Siguiente paso

1. **Precios unitarios:** leer los anexos de precios de los 9 contratos por precios unitarios o monto agotable. Son documentos de SECOP II; cada descarga se pide antes con nombre, fuente y tamaño. De ahí salen los COP/m³ de demolición y disposición que ejecutan los municipios.
2. **Tarifas de escombrera y de celda de asbesto:** siguen pendientes (sección 7, punto 2).
3. **E3 (#392):** sigue bloqueado. Con los precios unitarios de los anexos se puede rehacer la sección 6.

### 8.5 Anexos de precios (descargados a mano el 2026-11-29)

SECOP II bloquea la descarga automática con un firewall anti-bots, y no se intentó saltarlo. El usuario descargó a mano 15 documentos de 9 contratos; se leyeron localmente.
- **Datos:** `data/escombros/e0b_anexos_precios.json`, sin nombres de propietarios ni de contratistas y sin direcciones.
- **Naturaleza de los precios:** son presupuestos oficiales, estudios de mercado y una cotización adoptada en estudios previos. Son precios **previstos**, no costos ejecutados.
- **Sin leer:** tres documentos de Manizales son escaneos sin texto y quedan pendientes de OCR.

**Costo por m² construido, todo incluido** (demolición, selección, cargue, transporte, disposición e indirectos):

| Contrato | m² construidos | Total (COP/m²) | Costo directo (COP/m²) |
|---|---|---|---|
| Cali, 22 viviendas y locales (cotización adoptada) | 7.615 | **217.152** | 171.675 |
| Buenaventura, 44 viviendas, incluidos palafitos (presupuesto con APU) | 8.323 | **158.649** | 120.691 |

**Precios unitarios:**
- **Demolición, Buenaventura:** 106.436 – 112.608 COP/m³ de costo directo, y 139.878 – 147.989 COP/m³ con indirectos. Coincide con el rango INVIAS 201.5 de la sección 1.1.
- **Demolición, Cali (precio por m² construido):** 92.200 COP/m² con retroexcavadora y martillo, y 126.500 COP/m² con brazo largo. Selección y acopio del RCD: 30.400 COP/m². Transporte a botadero: 27.100 COP/m².
- **Escombro, Cali:**
  - retiro a botadero certificado, medido en volqueta: 101.287 COP/m³ (presupuesto institucional);
  - cargue, transporte y disposición o entrega en planta: **70.000 COP/t** (UAESP), con 114.285 t y 53.714 t contratadas.
- **Derechos de escombrera, Buenaventura:** 8.000 COP/m³.
- **Asbesto (sí aparece en los anexos, aunque no en el objeto del contrato):**
  - Buenaventura: empaque, transporte y disposición con gestor autorizado a **900.000 COP/t** (61,3 t, unos 7,4 kg por m² construido).
  - Cali institucional: retiro de teja de asbesto-cemento a **4.119 COP/kg**, es decir 4,1 millones COP/t, 4,6 veces más.
- **Maquinaria, Pereira (por hora, con IVA y estampillas):** retroexcavadora de orugas de 20–25 t a 428.400, o 810.900 con martillo. Minicargador con martillo a 408.000.

**Generación:**
- **Buenaventura:** calcula el escombro como volumen envolvente × 0,25 × 1,4 t/m³. Da **0,27 t y 0,68 m³ por m² construido**. El volumen coincide con Chennai (0,56–0,74 m³/m²); el peso queda por debajo del rango secundario de la sección 6 (0,30–1,37 t/m²).
- **Cali (UAESP):**
  - 63 edificaciones con colapso parcial, con escenarios de 146.840, 326.207 y 527.710 t (densidad aparente ≈ 1,12 t/m³);
  - 169.242 t ya recibidas en puntos limpios temporales.

### 8.6 La sección 6 con precios reales

- **Resultado:** en los dos contratos con m² construidos, demoler, separar, transportar y disponer cuesta **159.000 – 217.000 COP por m²**, indirectos incluidos. Eso cae dentro del rango estimado en la sección 6 (67.000 – 235.000).
- **Comparación:** frente a 1,8 millones COP/m² de construcción nueva, la cifra más baja que se encontró, es el **9 – 12 %**.
- **Asbesto:** aun con el precio más alto (4,1 millones COP/t) y la cantidad de Buenaventura (7,4 kg/m²), suma ≈ 30.000 COP/m².
- **Lectura:** en estos casos, «demoler cuesta más que construir» **no se sostiene**.
- **Límites:**
  - son 2 contratos;
  - los precios son previstos, no ejecutados;
  - la referencia de construcción nueva es una fuente comercial débil;
  - falta medir la demolición de edificios altos (Manizales, escaneos sin leer).

### 8.7 Segunda tanda: 20 documentos más y OCR (2026-11-29)

**Cómo se leyó:**
- El usuario descargó a mano 20 documentos más.
- Los escaneos se leyeron con Tesseract 5.4 (modelo `spa` de `tessdata_fast`), con el PDF renderizado a 200 dpi. El OCR de las tablas es imperfecto: cada cifra se cotejó con el total de su renglón cuando fue posible.
- Los certificados presupuestales (CDP y RP) no traen precios.

**Demolición por m² construido** (Manizales, estudios previos de edificaciones mayores, con precios unitarios del municipio para 2026). Se mide sobre el área en planta de cada nivel intervenido. No se pudo verificar si estos precios incluyen AIU.

| Renglón | COP/m² |
|---|---|
| Demolición combinada, manual y mecánica | 196.697 |
| Estabilización temporal | 4.684 |
| Cargue y evacuación interna del RCD | 22.821 |
| Transporte a centro de aprovechamiento o gestor, hasta 25 km | 54.975 |
| **Suma por m²** | **279.177** |

- **Precios por unidad:** se suman 2,21 millones por apartamento u oficina para desmantelar elementos no estructurales, y 1,35 millones para clasificar el RCD.
- **Comparación:** con unidades de unos 60 m², el total ronda **340.000 COP/m²**. Es más que en Cali y Buenaventura, pero sigue siendo el ≈ 19 % de 1,8 millones COP/m².
- **Exigencia de aprovechamiento:** **el contrato exige llevar el RCD pétreo y el metálico a un centro de aprovechamiento.** Es el único de los leídos que lo hace explícito.

**Tarifas de escombrera (punto 2 de la sección 7, ahora con datos):**
- **Armenia:** derechos de disposición final a **55.000 COP/m³**, para 1.700 m³.
- **Buenaventura:** derechos ambientales de escombrera a 8.000 COP/m³ (sección 8.5).
- **Manizales:** disposición en botadero hasta 25 km a 47.483 – 61.231 COP/m³ suelto, transporte incluido. Retiro y disposición en sitio autorizado a 149.712 COP/m³.

**Transporte y cargue:**
- **Armenia:** viaje de volqueta hasta 12 km a 180.000 COP (7 m³) o 360.000 COP (15 m³), es decir ≈ 24.000 – 25.700 COP/m³. Cargue manual a 31.249 COP/m³.
- **Anserma:** volqueta a 2.039 COP por m³·km en vía pavimentada y 2.266 en vía destapada, sin IVA. Coincide con el INVIAS T0010032 (975 – 1.870 COP/m³·km), algo por encima.
- **Bugalagrande:** acarreo hasta 10 km a 27.641 COP/m³ y cargue a máquina a 6.166 COP/m³.
- **Alquiler de volquetas (por día):** 7 m³ a 952.000 COP con IVA (Valle). Sencilla a 990.223 COP y doble troque a 1.407.160 COP, ambas sin IVA (Anserma).

**Demolición por elemento** (vivienda pequeña e institucional):

| Renglón | Rango (COP) | Fuentes |
|---|---|---|
| Muro de mampostería, por m² de muro | 16.700 – 104.143 | Manzanares, Palestina (con retiro y disposición) y Cali institucional (hasta 10 m de altura) |
| Muro de bahareque, por m² | 32.766 | Palestina |
| Muro de adobe, por m² | 6.533 | Bugalagrande |
| Concreto reforzado, por m³ | 61.000 – 220.324 | Manzanares (losas y mesones) y Palestina (estructura) |
| Estructura existente, por m³ | 127.980 | Condoto (el proceso viene numerado 2025: puede ser anterior al sismo) |
| Desmonte de cubierta de fibrocemento, zinc o barro, por m² | 15.507 – 34.016 | Palestina, Manzanares, Bugalagrande y Buenaventura |

**Alquiler de maquinaria con martillo (por hora):**
- **Retroexcavadora de orugas de 20 – 25 t:** 675.000 COP en Santa Rosa de Cabal (propuesta) y 810.900 COP en Pereira (con IVA y estampillas).
- **Minicargador:** 214.983 – 459.000 COP.

### 8.8 Estado de la pregunta de la sección 6 con todo lo leído

| Fuente | COP por m² construido, todo incluido | Proporción de 1,8 millones COP/m² |
|---|---|---|
| Buenaventura (viviendas, palafitos) | 158.649 | 9 % |
| Cali (22 viviendas y locales) | 217.152 | 12 % |
| Manizales (edificaciones mayores; estimado con unidades de 60 m²) | ≈ 340.000 | ≈ 19 % |

- **Con disposición y asbesto incluidos:** aun sumando la tarifa de escombrera más alta (55.000 COP/m³ × 0,68 m³/m² ≈ 37.000 COP/m²) y el asbesto más caro (≈ 30.000 COP/m²), ninguna fuente pasa del 25 % del costo de construir.
- **Conclusión:** con los precios públicos de 3 municipios, **«demoler cuesta más que construir» no se sostiene**.
- **Límites:**
  - los precios son previstos, no ejecutados;
  - la referencia de construcción nueva es débil;
  - no hay ningún caso de demolición por implosión ni de edificios de más de 5 pisos con precio por m².
