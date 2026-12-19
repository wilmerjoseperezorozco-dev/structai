# Historial de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y versionado [SemVer](https://semver.org/lang/es/). La política completa de versiones, tags y milestones está en [`docs/VERSIONES.md`](docs/VERSIONES.md).

Cada versión corresponde a un tag `vX.Y.Z` sobre `master`. Los estados cerrados de investigación llevan además un tag `research/…` (ver la política). Las versiones `v1.1.0`–`v1.9.0` conservan también su tag descriptivo original por compatibilidad de enlaces.

## [Sin publicar]

Nada todavía.

## [1.17.0] — Fundamentos de ingeniería, salida tipada en todos los motores y API en AWS

Periodo: 9 de noviembre – 19 de diciembre de 2026. Son 539 commits desde la v1.16.0 (`cca89c0`). Aquí va lo principal; el detalle está en los PR enlazados en cada issue.

### Agregado
- **Fundamentos de ingeniería civil (épica #1237):** ningún motor se salta un fundamento.
  - **motor-estatica** (#1238, F1–F3): cuerpos rígidos 2D y 3D, determinación y estabilidad, armaduras, cables, secciones compuestas y fricción seca.
  - **motor-resistencia** (#1239, F1–F3): axial, torsión (incluidas las secciones rectangulares macizas, con la serie de St. Venant), flexión, cortante, esfuerzos combinados y círculo de Mohr, pandeo con los factores K de diseño, resistencia por F.2.5.3 y ejes torsionales hiperestáticos.
  - **motor-analisis** (#1240 F1): rótulas de extremo por condensación estática; diagramas N, V y M y deformada, con los puntos notables exactos.
  - **Verificación en cada respuesta** (#1245): residuo de equilibrio global del pórtico. **Idempotencia** (#1246): la misma solicitud da el mismo resultado.
- **Salida totalmente tipada:** los motores pasaron a contrato uniforme con valor tipado (`extra=forbid`), sin resultados genéricos (#356, #357). El contrato de la API está versionado y vigilado por el CI.
- **Estructuras de concreto (NSR-10 C):**
  - Avalúo de cargas B.3 y B.4 (#444), losas maciza y placa plana con punzonamiento, y columna biaxial.
  - Nudo DES y DMO (C.21.7, C.11.10), barras #9–#18, traslapos C.12.15 y despiece (`POST /concreto/despiece`).
  - Estribos de punzonamiento (#574), inactivos en la API hasta tener un ejemplo publicado.
- **Columnas multimaterial** (#490), con concreto, acero, madera y guadua, y el óptimo de menor masa.
- **Edificio 3D:** análisis modal y espectral, diseño (`/orquestador/edificio-3d/diseno`), columnas rectangulares, costo por ítems de obra, viento B.6 completo, deflexiones C.9.5 y carga viva alternada.
- **Pórtico por pisos** con optimalidad acotada y declarada (#1202).
- **Topología a puntal-tensor** (#1195, #1203): SIMP 2D validado contra el MBB publicado, verificador NSR-10 Apéndice C-A, catálogo (viga alta, ménsula, extremo rebajado, encepados) y anclaje de tensores.
- **Contención y excavaciones** (#547): tablestacas y pantallas con estratos y agua, falla de fondo y sifonamiento, varios niveles de apoyo y anclajes, y asentamientos y riesgo de los vecinos.
- **Más motores:**
  - geotecnia completa del Título H, pilotes H.4 y CCP-14, exploración geotécnica H.3 y licuación v2 (Boulanger e Idriss, medida contra NGL);
  - redes de agua (gradiente, bombas, válvulas, periodo extendido y golpe de ariete);
  - acero formado en frío F.4, PTAP, PTAR y lagunas, programación de obra CPM y PDM, escombros y priorización de vivienda;
  - edificaciones existentes A.10 (#549 F0 y F1), sin desplegar.
- **Incendios:** solo la hidráulica de rociadores, con alcance tipado (#336, #1221). La resistencia al fuego no está incluida.
- **Gobernanza RVI y DVT** (#578): registro central de hipótesis, reglas de abstención, protocolo de Graduación, paquete de evidencia verificado en el CI y perfiles de diseño `confiabilidad_optima` / `norma_estricta`.
- **Integridad** (#656): reglas R12–R19, entre ellas que ningún código probado quede sin endpoint (trinquete R16).
- **Web** (#210, en pausa): portada generada desde el repositorio, calculadora de vigas en WebAssembly, páginas de motores, changelog y seguridad, ayuda y ajustes.
- **Demo sísmica** (#1265): un mismo sismo sobre tres pórticos, con El Centro 1940 y un sintético compatible con el espectro NSR-10, en `scripts/demo/` y en el README.

### Corregido
- **Auditoría sistémica** (#933, #559, #573): más de 150 hallazgos confirmados y corregidos por lotes, con reproducción antes de cada arreglo. Algunos ejemplos:
  - el exponente k de A.4.3.2;
  - la presión dinámica igual a la carga piezométrica menos la cota del nodo;
  - un solo peso unitario del concreto, 23,52 kN/m³;
  - εy = fy/Es en el límite de compresión controlada;
  - la exención de deriva de A.6.4.1.5 condicionada;
  - f'c mínimo por capacidad de disipación.
- **Entradas:** todos los núcleos rechazan NaN, infinitos, booleanos usados como magnitud y claves desconocidas, con límites de dominio declarados.
- **Conformidad:** ningún motor declara «cumple» sin evidencia. La memoria de cálculo distingue CUMPLE, NO CUMPLE y NO EVALUABLE.
- **Pavimentos** (#106): pavimento rígido con la ecuación AASHTO-93 (k y S'c), sin la conversión desde el SN.
- **Por pisos** (#1266): sin análisis redundantes; declara si la búsqueda por pisos llegó a correr.

### Investigación (preregistrada; los resultados negativos se publican)
- **Teoría E del diafragma:** R_piso corroborado en forma débil en plantas regulares; E3 (plantas irregulares) NO PASA.
- **Arroyos del Caribe y teoría A** (#629, #631): A-v2 corroborada en forma débil en la región Andina.
- **Rescate de reglas de abstención** (#601): #602, #603 y #607 NO PASAN.
- **Formas de columna** (#541): H1 NO PASA.
- **Mano de obra real** (#528): H2 NO PASA, +16 %.
- **Tiempo de punta a punta de StructAI** (#1264): H1 NO PASA. La mediana local fue 132 s y la búsqueda por pisos no alcanzaba a correr. Ver la sección Corregido.
- **Experimento controlado** #648: preregistrado (#653) y en curso. Sus resultados no se miran hasta que termine.

### Cambiado
- **La API de producción pasó de Cloud Run a AWS Lambda** (2026-12-09). Se despliega con GitHub Actions y OIDC, con aprobación manual, y tiene un arranque en frío reducido (#1040).
- **Supabase dentro del plan gratuito**, con un índice RAG local.
- **Zenodo:** `.zenodo.json` tenía la versión fija en «0.1.0» desde julio y la descripción de la v1.0, así que las 17 versiones archivadas salieron con esos datos. Ahora lleva la versión del release y una descripción vigente. `changelog.py --fijar-version` lo escribe y `--verificar-release` falla si no coincide con el tag.

### Limitaciones documentadas
- **Producción no incluye todo este release:**
  - Lo desplegado es `b31e4cf` (2026-12-17).
  - Lo mergeado después sigue sin desplegar: motor-estatica, motor-resistencia, rótulas y diagramas, y el arreglo de por pisos. El despliegue está previsto para el 2026-12-20 (#1267).
- **Por pisos:** en un pórtico de 5 pisos la búsqueda por pisos aún no alcanza a correr dentro de los 40 s. La respuesta lo declara y entrega el pórtico uniforme verificado (#1268).
- **Desactivados hasta medir:** el verificador dimensional (#577) y los estribos de punzonamiento.
- **Sin validación externa:** ningún motor tiene todavía la validación de un ingeniero externo. El protocolo de etiquetado está en #1273.

## [1.16.0] — Precios y costos de obra, plugins del chat y comparación de métodos

Periodo: 7–8 de noviembre de 2026.

### Agregado
- **Plugins determinísticos del chat** (`packages/construdata/plugins_chat.py`, issue #104): fase de ENSO por región, vigencia de normas, revisión de un precio, insumos de una actividad INVIAS, susceptibilidad a movimientos en masa por municipio e **informe de sitio** (reúne los datos oficiales del municipio, la susceptibilidad, el contexto de ENSO y los títulos de la NSR-10 a consultar). El modelo de lenguaje solo explica; cada plugin lleva su fuente, su fecha y sus límites, y nunca rompe el chat. 70 pruebas.
- **Modo degradado:** si Groq y OpenAI no están disponibles y algún plugin respondió, se devuelve esa respuesta verificada en lugar de un error. El informe de sitio se entrega sin pasar por el modelo de lenguaje.
- **Susceptibilidad municipal:** mapa oficial del SGC más un índice relativo de StructAI validado contra él; se omite en las regiones donde no concuerda (Andina ρ = 0,10; Pacífica ρ = −0,26).
- **Revisión de precios y recomendador de insumos** (`motor-apu`): tamizaje robusto frente al catálogo IAD con umbral conforme, y sugerencia de insumos por vecinos.
- **Documentación:** `docs/ESTADO_DEL_ARTE.md` (brecha y estado del arte por línea), `docs/investigacion/oceanos_azules_y_plugins.md`, `docs/investigacion/relaciones_no_lineales_con_rezago.md`, política de versiones y portada nueva.

### Investigación (todas con protocolo preregistrado; los resultados negativos se publican)
- Precios y costos: revisión de precios y recomendador (`research/precios-p1-p3`); transmisión de TRM y petróleo al ICOCIV y Monte Carlo del costo en riesgo (`research/icociv-p3-p4`); costo paramétrico de pavimentos y periodo de retorno de alcantarillas (`research/costo-parametrico`).
- Caudales y clima: métricas del RAG sin LLM (`research/metricas-sin-llm`); anomalías de caudal (`research/anomalias-caudal`); coherencia espacio-temporal (`research/coherencia-anomalias`); respuesta de los máximos anuales a ENSO (`research/h4-prima`); relación no lineal con rezago ONI/TNA → clima del Caribe (`research/rezagos-no-lineales`).
- Susceptibilidad y datos: frecuencia de crecientes y H6 (`research/protocolo-21`, `-24`, `research/h6`); valor informativo y costo de los datos (`research/valor-informativo-p0-p1`); comparación con modelos no medidos antes (`research/comparativo-modelos`).

### Corregido
- **`motor-vias` (issue #103):** el diseño de pavimento flexible usaba los coeficientes de AASHTO-93 (por pulgada) con espesores en cm, por lo que entregaba 5/15/15 cm en casi todos los casos y subdiseñaba para tránsito medio y alto. Ahora convierte unidades, redondea la subbase hacia arriba, permite fijar el espesor de rodadura y ya no declara «cumple» cuando la subbase requerida supera el máximo. El costo paramétrico se recalculó (ESAL 5 M y CBR 8 %: de 5/15/15 a 5/15/40 cm).
- **Enrutamiento:** una pregunta sobre un municipio colombiano podía ir al corpus de la E.030 de Perú (el enrutador contrastivo aceptaba confianzas de 0,40). Ahora se descartan los corpus de Perú y Ecuador si la pregunta menciona un municipio colombiano y no nombra esos países (problema de fondo en el issue #107).
- **Intervalos:** los de la curva de crecimiento de alcantarillas se ensancharon 1,3 a 2,1 veces al remuestrear por departamento (las estaciones no son independientes); el z robusto sin persistencia dejó de superar a la regla de producción de anomalías (p Holm 0,0875) y la mejora por persistencia se sostiene.
- **Versión:** la API reportaba `1.0.0`; ahora reporta la del release.

### Limitaciones documentadas
- **Sin desplegar a producción al publicar este release:** el despliegue a Cloud Run es manual.
- **Pavimentos (issue #106):** la conversión del pavimento rígido (SN/0,39) y los espesores mínimos por tránsito no están verificados contra el Manual de INVIAS; no usar el costo paramétrico como diseño.
- **Precios:** la sensibilidad ante un error ×10 es 0,64 (criterio 0,90); el ítem «Cemento Gris» del catálogo mezcla unidades (issue #105).
- **Periodo de retorno de alcantarillas:** el óptimo cae en el borde de la malla (T = 100) y es casi insensible al costo; no se emite recomendación.
- **ENSO:** existe dentro de la muestra pero no mejora la predicción de crecientes, energía ni (de forma robusta tras corregir por comparaciones múltiples) lluvia mensual; se usa como contexto.
- **Calidad del RAG:** proxy de alucinación numérica de 15,4 %, latencia p95 de 81 s y Títulos A y B de la NSR-10 con 45,6 % y 41,9 % de cobertura verbatim.
- **Integración continua:** la batería de integración de `apps/api` falla mientras OpenAI no tenga crédito (el CI fuerza OpenAI para proteger la cuota de Groq, issue #53).

## [1.15.0] — Programa de investigación del Caribe y registro de vigencia normativa

Periodo: 6–7 de noviembre de 2026.

### Agregado
- Programa de análisis con datos abiertos y satelitales para el Caribe colombiano: relieve (Copernicus DEM), agua superficial (Sentinel-1), HAND, precipitación CHIRPS v3 y cruces con emergencias UNGRD. Todos los análisis tienen protocolo preregistrado y reportan también los resultados nulos.
- Protocolos 15, 16, 22 y 23 (sensibilidad de la lluvia a ENSO, contraste con el mapa de amenaza del SGC, susceptibilidad por pesos de evidencia y fórmulas candidatas). Tags `research/protocolo-15`, `-16`, `-22`, `-23`.
- Apéndice A-4 de la NSR-10 (Aa, Av, Ae y Ad por código DANE) ingestado desde el PDF y consolidado con el Decreto 092 de 2011.
- Registro de normas con estado de verificación y cadenas de modificación (`normas_registro`, `normas_modificaciones`).
- Registro de riesgos de la investigación y bibliografía verificada (`docs/investigacion/`).
- Series del DANE (IPC, PIB trimestral, cemento gris) con verificación cruzada y geografía de precios INVIAS 2026-1.

### Corregido
- Referencia errónea a un decreto como consolidación de la NSR-10 (era de subsidios de vivienda): corregida en base de datos, migraciones y documentación.
- Valores oficiales del Manual INVIAS 2008 en `motor-vias` (radios, distancia de parada y de adelantamiento) y pendientes máximas según la Tabla 4.2.
- La respuesta de precios ya no presenta la fecha de carga como fecha del precio ni da combustibles desactualizados como vigentes.
- Aviso de IA siempre visible en el chat (issue #85) y RLS habilitado en `microzonificacion_sismica_local`.

### Evaluación
- Paquete `eval-stats` y análisis estadístico retroactivo de los scorecards RAGAS (issue #95).

## [1.14.0] — Análisis geoespacial de amenazas, microzonificación y servidor MCP

Periodo: 29–30 de septiembre de 2026.

### Agregado
- Cruces con datos reales de movimientos en masa, pendiente (SRTM), geología, distancia a cauces, deforestación, sismos UNGRD, ONI y caudal IDEAM (issue #61). Se publican también los resultados nulos.
- Microzonificación sísmica local de Bogotá, Cali y Pereira, en producción como aviso informativo (issue #76).
- Factores de amortiguamiento (Eurocódigo 8 y ASCE 7-05/FEMA 450) como extensión opcional, trazable a NSR-10 A.3.8.1.
- Prototipo de servidor MCP que expone `/consultar` a clientes de IA (issue #78).
- Motor `motor-acero-frio` (NSR-10 F.4), MVP con ancho efectivo de Winter (issue #81).
- Cliente de deforestación IDEAM/SMByC por punto.

### Corregido
- Fórmula del espectro elástico NSR-10 A.2.6 en `motor-estructural`, que subestimaba Sa.
- Detección de la norma citada explícitamente en preguntas de motor (issue #58).

## [1.13.0] — Cierre verbatim de los Títulos A, B, J y F.5, y enrutador contrastivo

Periodo: 22–28 de septiembre de 2026.

### Agregado
- Cierre verbatim de los Títulos A (plan de 7 fases), B (con la decisión sobre las figuras Cp/GCp diferida al issue #56), J (incendios) y F.5 (aluminio, en 12 fases).
- Enrutador contrastivo de dominio por embeddings, conectado a producción como respaldo del enrutador por palabras clave; registro del método de enrutamiento por consulta (issue #35).
- Exportación del dataset de fine-tuning QLoRA desde corridas RAGAS reales y verificación de 105 casos.
- Trabajo de grado sustentado y aprobado con calificación Meritorio (4,7/5,0).

### Corregido
- Normalización de tildes en el enrutamiento (issue #59).

## [1.12.0] — Operación del RAG y motor de vulnerabilidad de vivienda

Periodo: 16–18 de septiembre de 2026.

### Agregado
- Caché de respuestas exactas, límite de tiempo a Groq y registro de costo de OpenAI.
- Sistema de feedback cerrado (backend y botones 👍/👎).
- Paquete reutilizable `rag-audit-kit` y CI de cobertura de ingesta que bloquea regresiones.
- Tabla paraguas `proyectos` cruzando los motores.
- Motor determinístico de vulnerabilidad de vivienda (checklist AIS, Título E), Fase 1 del issue #51.

### Corregido
- La CI ya no compite con la cuota de Groq de producción (issue #53).

## [1.11.0] — NSR-10 verbatim, integridad del corpus y evaluación RAGAS

Periodo: 31 de agosto – 13 de septiembre de 2026.

### Agregado
- Ingesta verbatim de los Títulos C, D, F y K, cierre del Título H (H.1–H.10) y ampliaciones de A y B.
- Auditoría numeral por numeral de los 11 títulos de la NSR-10.
- Evaluación RAGAS con n = 278, índices HNSW en las tablas de embeddings, catálogo de datos formal y auditoría de cambios a `profiles`.
- Búsqueda de precios con sinónimos regionales, deduplicación y refuerzo de sinónimos exactos.

### Corregido
- Re-troceo de todo el corpus: 493 chunks se truncaban en silencio por límite de tokens.
- Paginación silenciosa en la zonificación de Perú y en el Aa/Av por municipio (se perdía el 47 % de los distritos peruanos).
- CI en rojo por reranker sin cachear y Node desalineado.

## [1.10.0] — Replicabilidad internacional, seguridad y producto

Periodo: 24–28 de agosto de 2026.

### Agregado
- Corpus de Perú (E.030, edición vigente RM 183-2026-VIVIENDA) y Ecuador (NEC-SE-DS), conectados a `/consultar`, con búsqueda híbrida RRF.
- Señal de vulnerabilidad de vivienda (Sisbén IV) cruzada con amenaza sísmica SGC, e histórico de emergencias UNGRD por municipio.
- Aviso de responsabilidad profesional determinístico (issue #18).
- Plan Pro de lanzamiento, rol de administrador y checkout.
- SEO base y datos estructurados.

### Seguridad
- RLS activado en 11 tablas públicas; cabeceras HTTP de seguridad en la API.
- Parches de vulnerabilidades reales de dependencias (backend y frontend) y auditoría de superficie clásica (SQLi, XSS, DDoS, sesión, fuerza bruta).

### Corregido
- La E.030 de Perú se había cargado con la edición 2019 cuando la vigente era otra: se reemplazó por la RM 183-2026-VIVIENDA y se añadió la regla de verificar vigencia antes de ingestar.

## Versiones anteriores

`v0.1.0` y `v1.0.0`–`v1.9.0` están descritas en sus [releases de GitHub](https://github.com/wilmerjoseperezorozco-dev/structai/releases).
