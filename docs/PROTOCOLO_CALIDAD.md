# Protocolo de calidad de StructAI

Este protocolo existe porque, el 28 de noviembre de 2026, una sola revisión encontró once defectos que llevaban semanas o meses en producción. Ninguno lo detectó el CI. Todos tenían prueba verde.

No eran errores de una fórmula aislada. Eran cinco **clases** de error que se repetían. Cada regla de abajo nace de un defecto real y dice **qué guarda la hace cumplir**: un chequeo automático en el CI cuando se puede, o un punto de la lista de revisión cuando no.

> Regla de oro: **si un defecto llegó a producción, se agrega la guarda que lo habría detenido, no solo el arreglo.**

## 1. Lo que pasó y por qué no lo vio nadie

| Defecto (2026-11-28) | Clase | Por qué pasó el CI | Guarda nueva |
|---|---|---|---|
| Zona sísmica por departamento: no cuadraba con el Apéndice A-4 en ninguna de las 31 capitales; Villavicencio, Yopal, Mocoa, Neiva, Bucaramanga y Popayán subclasificadas (#369) | Dos fuentes de verdad | Las pruebas copiaban la tabla equivocada | R1, R4 |
| Gerencia: EAC «compuesto» usaba SPI = 1; un método desconocido devolvía BAC; CPI = 0 con AC = 0 (#368) | Adivinar | Las pruebas solo cubrían el caso feliz | R2 |
| USCS: «?» con HTTP 200 sin límites de Atterberg; «GP» sin Cu ni Cc; «GM» sin límites; MH en grava daba GC; IP = 7 daba CL; «posiblemente orgánico» con una heurística inventada | Adivinar / centinela | Una prueba verificaba literalmente el «?» | R2, R4, R5 |
| AASHTO: A-2-6 y A-3 inalcanzables, A-1 sin tamices, A-7 sin separar, IG con decimales y redondeo al par | Rama muerta | La prueba recalculaba con la misma fórmula del código | R4, R10 |
| USCS aceptaba 10¹² % de finos; 29 porcentajes sin máximo; 179 campos numéricos sin ningún límite | Entrada sin frontera | Nadie probó entradas absurdas | R3 |
| `/vias/topografia/cierre` respondía 500 con distancia negativa | Error interno | Igual | R5 |
| Deformación: «cumple» en concreto comparaba contra f'c con inercia bruta; mampostería tratada como concreto (#368) | Modelo fuera de su dominio | El código hacía lo que decía; lo que decía no aplicaba | R11 |
| La web seguía pidiendo «departamento o capital» después de que la API pasó a municipios; un 422 se mostraba «[object Object]» | Consumidor sin actualizar | El PR de la API no tocó la web | R6 |
| 16 páginas heredaban el canonical «/» de la portada (#370 y este PR) | Herencia invisible | Nadie revisa metadata página por página | R7 |
| Umami programado pero apagado en producción; `.env.example` con 5 de 31 variables y sin archivo para la web | Configuración no documentada | El código funciona sin las variables | R8 |
| `motor-apu` y `motor-deformacion` sin `pydantic` declarado (#368) | Dependencia implícita | Funcionaba porque el venv local la tenía | R10 |
| (2026-12-09, #656) 11 de 20 hipótesis graduadas a motor sin endpoint; 26 de 30 reglas de abstención registradas que ningún código aplicaba, y la portada anunciaba las 30 como activas; 4 routers sin prueba propia | Graduado que no se usa | Cada guarda miraba su capa: el registro verificaba fuentes, el CI de API verificaba rutas, nadie cruzaba registro → código → API | R12, R13, R14, R15 |
| (2026-12-21, #1325) El gradiente de salida bajo tablestaca salía hasta 7 % corto y el factor de seguridad, optimista; la diferencia entre dos mallas era menor que el error real | Error numérico sin acotar | La guarda comparaba el método consigo mismo; la prueba miraba el caudal, no la magnitud de seguridad | R21 |
| (2026-12-21, #1324) #1242 se cerró como completo sin chorros ni álabes, que estaban en su alcance | Cierre sin cotejar | Nadie comparó punto por punto el alcance con lo entregado | R20 |
| (2026-12-21, #1199) La memoria PDF de AquAI buscaba campos que los motores no devuelven: casi todas las celdas salían con «—», y afirmaba una calibración del IDEAM inexistente | Consumidor sin actualizar | La prueba solo miraba que el archivo fuera un PDF | R22 |
| (2026-12-24, #1540) Desde el 2026-09-28 el chat mandaba el 80 % de las preguntas del banco NSR-10 a otro tema y no buscaba en la norma; antes llegaba el 86 % | Pieza buena, camino roto | El cambio se aprobó con 23 casos y uno solo de la NSR-10; las mediciones posteriores llamaban al buscador directamente, sin pasar por el reparto | R26 |

## 2. Reglas

Cada regla dice cómo se verifica. **Auto** = el CI falla si se rompe. **Revisión** = punto obligatorio de la plantilla del PR.

| # | Regla | Cómo se verifica |
|---|---|---|
| **R1** | **Una sola fuente por dato normativo.** Una tabla de la norma (zonas sísmicas, coeficientes, precios) vive en un solo módulo; los demás la importan. Nunca se copia «resumida». | Revisión. Cada tabla cita su fuente y su vigencia (como `a4.py`). La matriz de coherencia (`docs/coherencia_motores.json`) declara qué magnitud produce cada motor. |
| **R2** | **Nunca adivinar.** Si la norma necesita un dato que no llegó, se responde **422 diciendo cuál falta y qué norma lo pide**. Prohibido: valores centinela (`"?"`, `-1`, `"N/A"`), suponer el caso más común, o caer en silencio a otro método. | **Auto** (centinelas): `apps/api/tests/test_robustez_entradas.py`. Revisión para los respaldos silenciosos (`except: return default`, `dict.get(metodo, otro)`). |
| **R3** | **Toda entrada física tiene frontera.** Cada campo numérico de un esquema declara `ge/gt/le/lt` y `allow_inf_nan=False`; los porcentajes llevan `le=100`, salvo excepción física escrita (la humedad gravimétrica). Las coherencias entre campos (N.º 4 ≥ N.º 200, IP ≤ LL, D10 ≤ D30 ≤ D60) van en un `model_validator`. | **Auto**: trinquete de campos sin límite (55 y solo puede bajar) y «todo porcentaje tiene máximo», en `test_robustez_entradas.py`. `test_rechazo_campo_a_campo.py` exige 422 al dañar un solo campo de una solicitud válida (límites, listas, NaN e infinito) y que todo modelo de entrada con decimales prohíba NaN. |
| **R4** | **Las pruebas comparan contra una referencia independiente**, nunca contra la salida del propio código: solución analítica, ejemplo publicado, tabla oficial o cálculo a mano escrito en el comentario. Un número esperado sin fuente no es una prueba. | Revisión. En la plantilla del PR. |
| **R5** | **Ningún 500 por datos del usuario.** Un error de dominio se lanza como `ValueError` en el motor y el router lo convierte en 422. | **Auto**: `test_robustez_entradas.py` manda a **todos** los endpoints POST de cálculo cinco cuerpos (vacío, ceros, negativos, justo en el borde declarado y enormes) y falla con un 500, si tarda más de 20 s o si devuelve un centinela. Los cuerpos se generan del esquema OpenAPI, así que un endpoint nuevo queda cubierto sin escribir nada. |
| **R6** | **Cambiar un contrato es cambiar sus consumidores en el mismo PR.** Si cambian las entradas o salidas de un endpoint, se busca quién lo llama (`grep -rn "/ruta" apps/web/src packages/orquestador`) y se actualiza: formulario, textos, ayuda. La web muestra los 422 con `lib/error-api.ts`. | Revisión, con el diff de `docs/api/openapi.json` a la vista (el CI exige regenerarlo). |
| **R7** | **Cada página web declara qué es para los buscadores:** indexable (canonical propio + sitemap) o `noindex`. Las páginas detrás del login son `noindex`. | **Auto**: `scripts/inventario/seo_web.py --verificar`. |
| **R8** | **Toda variable de entorno está documentada**, y **todo lo que se anuncia está encendido en producción.** El código que lee una variable la tiene en su `.env.example` (nombre y valor seguro, nunca la clave). Después de cada despliegue se revisa la lista de §4. | **Auto** (documentación): `scripts/inventario/variables_entorno.py --verificar`. Revisión (producción): §4. |
| **R9** | **Los archivos generados no se editan a mano, y los PR que los tocan se mergean de a uno.** `openapi.json`, `ENDPOINTS.md`, el catálogo del README, el registro y la matriz se regeneran. Tras mergear un PR que los cambia, el siguiente se actualiza con master y espera su CI antes del merge. | **Auto**: los `--verificar` del CI. Proceso: §3.7. |
| **R10** | **Lo que un paquete importa, lo declara**, y **no hay ramas inalcanzables.** Las dependencias van en `requirements.txt` o `pyproject.toml`. Una rama que ninguna entrada válida alcanza es un defecto, no código de reserva. | **Auto**: el CI de motores instala cada paquete aislado. Medición: `pytest --cov --cov-branch` muestra las ramas que nunca se ejecutan. |
| **R11** | **Un modelo solo responde dentro de su dominio.** Si la teoría no aplica (concreto fisurado con inercia bruta, mampostería con fórmulas de concreto), el resultado sale con `cumple = null` y una advertencia que cita la norma, o con `en_borde_dominio = true`. | Revisión adversaria (`docs/registro_motores.json`). |
| **R12** | **Lo que se gradúa a motor se puede llamar.** Toda hipótesis con destino `MOTOR` en el registro declara en `endpoints` la ruta del API que la ejecuta (`"POST /ruta"`), y esa ruta existe. Graduar algo que nadie puede llamar no es graduarlo. | **Auto**: `scripts/inventario/integridad.py --verificar`. Una ruta declarada que no existe falla siempre; las hipótesis sin endpoint van en trinquete (11 al 2026-12-09). |
| **R13** | **Toda regla de abstención se aplica en algún lado.** Una regla registrada que ningún código de ejecución consulta no protege a nadie: tiene que haber un archivo que use `contrato_motor.abstencion` y nombre su `tema` o `uso`, o la regla declara `solo_registro` con el motivo. Lo que se anuncia cuenta solo las reglas aplicadas. | **Auto**: `integridad.py` (trinquete: 26 de 30 sin consumidor al 2026-12-09, #659). |
| **R14** | **Todo router tiene prueba propia** que llama a sus rutas: un caso calculado a mano (R4), un 422 con el dato que falta (R2) y la forma del contrato. La prueba genérica de robustez (R5) no cuenta, porque no mira valores. | **Auto**: `integridad.py` (trinquete: 4 al 2026-12-09, #663). |
| **R15** | **La web solo llama rutas que existen.** Toda ruta del API que aparece en `apps/web/src` está en `docs/api/openapi.json`, salvo las montadas aparte y declaradas con su motivo (`RUTAS_FUERA_DE_OPENAPI`). | **Auto**: `integridad.py` (0, sin trinquete). |
| **R16** | **Nada de cálculo queda extraviado.** Toda función o clase pública de `packages/*/src` es alcanzable desde `apps/api` (se siguen las llamadas por nombre), o su paquete declara en `PAQUETES_SIN_API_A_PROPOSITO` por qué no va al API. Un módulo nuevo entra con su endpoint en el mismo PR, o con un issue enlazado que diga cuándo se conecta. | **Auto**: `integridad.py` (trinquete: 291 definiciones, 4.363 líneas al 2026-12-16, #1202). `--detalle` lista lo extraviado por módulo. |
| **R17** | **Una pieza está terminada solo cuando se puede usar**: motor + endpoint con prueba de router + entrada en el catálogo (`docs/motores.json`) + pantalla web, o el motivo escrito para no tenerla + desplegada. Lo que falte se escribe en el PR como «no terminado: falta X» y queda en un issue abierto. | Revisión. Lista de §3.9. |
| **R18** | **Ninguna rama vive sola.** Una rama con commits que no están en master tiene PR (borrador vale) o se borra. Un PR abierto más de 30 días sin movimiento se revisa: se cierra con motivo o se rescata. | Revisión mensual (§6), con `git for-each-ref` y `gh pr list`. |
| **R19** | **Antes de crear, buscar.** Antes de afirmar «no existe» o de escribir un motor, se busca en el repositorio (`git grep`, `docs/MAPA_CAPACIDADES.md`, issues). Lo que se encuentra se reutiliza o se conecta; no se duplica. | Revisión. El 2026-12-16 se afirmó «no hay subrogados» cuando existían desde #275. |
| **R20** | **Un issue se cierra solo con su alcance cotejado punto por punto.** El PR que dice «Closes #N» lista cada punto del alcance con el endpoint y la prueba que lo cubren. Lo que falte se queda en el issue abierto o pasa a uno nuevo enlazado; no se resume como «completo». | Revisión: casilla de la plantilla del PR. |
| **R21** | **Un método numérico se valida contra algo que no sea él mismo.** Mallas, series, integraciones e iteraciones se comparan con una solución exacta, publicada o de otro método, **en la magnitud que decide** (el factor de seguridad, no solo el caudal) y en un barrido que incluya los extremos del dominio. Dos mallas del mismo método no acotan el error. El sesgo que quede se corrige hacia el lado seguro y se declara. | Revisión, con el barrido como prueba del paquete (ejemplo: `test_barrido_contra_la_exacta` en `motor-suelos`). |
| **R22** | **Un informe se arma desde la salida tipada del motor y se prueba leyendo su contenido.** Nada de nombres de campo copiados a mano ni valores por defecto como «—» para un dato que debería existir. El informe calcula con las entradas; no recibe resultados. La prueba extrae el texto y busca los valores. | Revisión (ejemplo: `test_memoria_1199.py` en `motor-aquai`). |
| **R23** | **Un contrato de entrada no ignora lo que no entiende.** Todo esquema nuevo declara `extra="forbid"`: un opcional mal escrito no puede convertirse en silencio en el valor por defecto. | **Auto**: `test_compuerta_contratos.py` (0 esquemas abiertos, #1506) y `apps/web/e2e/contratos.spec.ts`, que compara lo que envía cada formulario con el contrato. |
| **R24** | **Un experimento cerrado deja código.** Lo confirmado pasa a función pura con pruebas; lo no confirmado, solo a abstención o advertencia; y cada error de instrumento, a una guarda que lo impida repetir. | Revisión (ejemplo: `contrato_motor.curva_gasto`; pendientes en #1511). |
| **R25** | **Lo que el motor supone, se dice.** Un número opcional nuevo sin valor por defecto declara en `supuestos_motor.json` qué valor usa el motor o qué deja de revisar si falta. | **Auto**: `test_supuestos_visibles.py` (trinquete: 277 sin declarar) comprueba que cada declaración sale en la respuesta y que, en cuatro casos, el valor declarado es el que se usa. |
| **R26** | **Lo que ve el usuario se mide por el camino que recorre el usuario.** Un cambio en el chat se mide con `ask_delegado`, no con el buscador suelto; sus casos incluyen el uso principal (NSR-10) y no solo lo que se quiere mejorar; y se leen al menos cuatro respuestas del modelo real antes de darlo por arreglado. | `test_guarda_reparto_nsr10.py`; lo demás, revisión. |

## 3. Pasos por tipo de cambio

### 3.1 Motor nuevo o fórmula nueva
1. Escribir primero la prueba con la referencia independiente (R4), en rojo.
2. Implementar. Datos faltantes → `ValueError` que diga cuál (R2). Fuera del dominio del modelo → advertencia o `en_borde_dominio` (R11).
3. Salida con `ResultadoMotor`: ecuación, referencia normativa y supuestos no vacíos.
4. Esquema con fronteras en todos los campos (R3).
5. Registrar en `docs/motores.json` lo que **no** cubre (límites con fuente) y regenerar el catálogo.
6. Correr las pruebas del paquete y `test_robustez_entradas.py`.

### 3.2 Tabla de datos normativos
1. ¿Ya existe en otro módulo? Si sí, se importa (R1).
2. Cotejar contra el documento oficial: al menos todas las capitales o todos los casos extremos, con una prueba que los recorra (como `tests/test_a4.py`).
3. Citar la fuente, el decreto o resolución y la vigencia en el propio módulo.

### 3.3 Endpoint nuevo o cambio de endpoint
1. Router con `Depends(get_current_user)`, límite de tasa y `ValueError` → 422 (R5).
2. Regenerar el contrato. Si el CI falla por versiones, se baja el artefacto `contrato-api` (ver `CONTRIBUTING.md`).
3. Buscar y actualizar los consumidores: web, orquestador, MCP (R6).
4. Salud del router (`/…/salud`) que diga lo que **no** expone.

### 3.4 Página web
1. Página pública: `metadata` con título, descripción, `alternates.canonical` y `openGraph.url`, y la ruta en `sitemap.ts`. Página privada: queda bajo `(app)` o `(auth)`, que ya son `noindex` (R7).
2. Si la página es `"use client"`, la metadata va en un `layout.tsx` de servidor del mismo segmento.
3. Formularios: los campos opcionales van con `required: false`; los errores se muestran con `mensajeDeError`.

### 3.5 Variable de entorno, servicio externo o integración
1. Documentar la variable en el `.env.example` de su aplicación (R8).
2. Si apaga o enciende algo visible (analítica, pagos, Sentry, un motor), agregarla a la lista de §4.
3. Configurarla en producción (AWS Lambda o Vercel) la hace el responsable del proyecto, no un agente.

### 3.6 Dependencia
1. Declararla en el paquete que la importa (R10).
2. Verificar la licencia (`scripts/inventario/verificar_licencias.py`: nada AGPL).

### 3.7 Merge y despliegue
1. Mergear solo los PR que el responsable nombra.
2. De a uno cuando tocan archivos generados (R9): mergear, actualizar el siguiente con master, esperar el CI y mergear.
3. Después del despliegue, revisar §4.
4. Un motor graduado o una versión nueva de un motor graduado se publica solo con su paquete de evidencia (`docs/evidencia/`, #613). El CI lo verifica, y el paso a VIGENTE exige revisión humana enlazada.

### 3.8 RAG e ingesta
Siguen las reglas de `CLAUDE.md`: verificar la vigencia de la norma antes de ingerir, comprobar con una consulta real de recuperación y correr las baterías `test_rag_*_regresion.py`.


### 3.9 Conectar una pieza extraviada (R16, R17)
1. Confirmar que nadie la llama: `python scripts/inventario/integridad.py --detalle`, y buscar el nombre en `apps/api`, `packages/orquestador` y `apps/web/src`, porque puede llegar por otro nombre.
2. Si es una hipótesis del registro, pasa por la graduación (#613): mientras sea CANDIDATA, el endpoint sale apagado o con advertencia, nunca como VIGENTE.
3. Si duplica un endpoint vigente (por ejemplo, dos pavimentos flexibles), se comparan ambos contra la referencia y queda una sola fuente (R1). La otra se borra.
4. El endpoint sigue §3.3: esquema de salida tipado (`extra=forbid`), prueba de router con un caso calculado a mano (R4, R14) y abstención (R2, R11).
5. Se regeneran los archivos en este orden (R9): registro de hipótesis → registro de motores → OpenAPI (el CI lo regenera; se baja su artefacto) → catálogo (`catalogo_motores.py`, que lee el OpenAPI) → matriz de coherencia, declarando el endpoint nuevo en `docs/coherencia_motores.json`. En el mismo PR se baja `MAX_DEFINICIONES_SIN_API`, y el CI lo exige.
6. Pantalla web, o el motivo escrito para no tenerla (por ejemplo, API solo para desarrolladores).
7. Un PR por módulo. El despliegue va por oleadas (`docs/PLAN_DESPLIEGUE_CONEXION.md`), con la decisión del responsable.
## 4. Lo que se anuncia y debe estar encendido en producción

Revisar después de cada despliegue y una vez al mes. Si algo de la lista está apagado, se apaga también lo que se anuncia, o se enciende.

| Qué | Cómo se comprueba | Estado al 2026-11-28 |
|---|---|---|
| Analítica Umami | `NEXT_PUBLIC_UMAMI_WEBSITE_ID` y `NEXT_PUBLIC_UMAMI_SCRIPT_URL` en Vercel; el script aparece en el HTML de la portada | **Apagada** (sin variables) |
| Vercel Analytics | Panel de Vercel | Encendida |
| Sentry (API y web) | `SENTRY_DSN` y `NEXT_PUBLIC_SENTRY_DSN`; la API avisa al arrancar si falta | Revisar |
| Google Search Console | Propiedad verificada y sitemap enviado | **Sin verificar** (lo hace el responsable) |
| Respaldo LLM (OpenAI) | Crédito disponible | **Sin crédito** |
| Motor estructural | `ENABLE_ESTRUCTURAL` | Apagado por RAM (declarado en el catálogo) |
| Pagos Wompi | Enlace de `NEXT_PUBLIC_WOMPI_CHECKOUT_URL` o el de `lib/freemium.ts`; aviso de modo prueba visible si aplica | Revisar |

## 5. Mapa de StructAI y qué guarda cubre cada parte

| Parte | Qué hace | Guardas automáticas | Hueco que queda |
|---|---|---|---|
| Motores de cálculo (`packages/motor-*`; lista en `docs/registro_motores.json`) | Cálculo determinista con norma citada | Pruebas por paquete, `ResultadoMotor`, catálogo y fichas verificados, robustez R3/R5 | Campos sin límite: la cifra es la de R3 (§2), atada por prueba a su trinquete; revisión adversaria pendiente en varios motores (`docs/registro_motores.json`) |
| API (`apps/api`) | Endpoints del contrato (`docs/api/openapi.json`), autenticación, límites de tasa | Contrato OpenAPI, trinquete de salida tipada, robustez, pruebas de routers | Los GET con parámetros y los endpoints de RAG/Supabase no pasan por la prueba de robustez |
| RAG (`/ask`, `/consultar`) | Respuesta con fuentes normativas | Baterías de regresión NSR-10 y motores, detector de alucinación numérica, cobertura de ingesta | Generador de respaldo sin crédito; benchmark del enrutador (#169) |
| Web (`apps/web`) | Portada, herramientas, app privada | Lint, build, E2E (`apps/web/e2e`), SEO (R7) | Los E2E de los paneles cubren casos sueltos, no todos los formularios |
| Datos y normas | Corpus NSR-10, NTC, A-4, precios | Cobertura de ingesta, vigencia de normas (`vigencia-normas.yml`), licencias | Auditoría completa de anexos A-4 (#189) |
| Configuración y despliegue | AWS Lambda (`infra/aws/desplegar.sh`), Vercel, Supabase | `.env.example` verificado (R8), escaneo de secretos | La lista de §4 es manual |

## 6. Auditoría periódica (mensual)

1. `pytest --cov --cov-branch` en cada motor: revisar las ramas que nunca se ejecutan (R10).
2. Revisar `docs/registro_motores.json`: motores sin revisión adversaria.
3. Bajar el trinquete `MAX_NUMERICOS_SIN_LIMITE` acotando campos (R3).
4. La lista de §4.
5. `python scripts/inventario/integridad.py`: bajar los trinquetes de R12–R14 y R16 cerrando lo que falte (#656, #1202).
6. Ramas y PR viejos (R18): `git for-each-ref refs/remotes/origin` contra `gh pr list --state all`.
7. Un defecto nuevo en producción → una fila en §1 y su guarda.
