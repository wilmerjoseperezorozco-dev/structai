# Plan para conectar el chat con los motores y los datos

Fecha: 2026-12-24. Épica #1514 (etapas #1515 a #1522). Reúne lo ya decidido en [asistencia conversacional](investigacion/ASISTENCIA_CONVERSACIONAL_2026-11.md) y en el [plan de conexión por oleadas](PLAN_DESPLIEGUE_CONEXION.md); no los reemplaza.

## 1. Qué está conectado hoy

Revisado en el código de master, no en la documentación.

| Puente | ¿Llega al chat? | Detalle |
|---|---|---|
| Normas (NSR-10, NTC, Res. 0330, INVÍAS) | **Sí** | Búsqueda y respuesta con citas |
| Municipio → amenaza sísmica, suelos, emergencias, caudales, vulnerabilidad | **Sí** | Se agrega al contexto cuando la pregunta nombra un municipio |
| Plugins sin modelo: El Niño, vigencia de normas, revisión de precio, insumos, susceptibilidad, informe de sitio | **Sí** | Los calcula el código; el modelo no toca las cifras |
| Precios y APU | **A medias** | Consulta el catálogo; no calcula cantidades ni un presupuesto |
| Coordenada → ficha del sitio (`/sitio`) | **No** | Funciona en el API, sin pantalla y sin chat |
| Motores de cálculo (194 rutas de envío; 62 tienen pantalla) | **No** | El chat explica su norma, pero no los ejecuta |
| Cadena sitio → pórtico → cartilla → despiece → costo | **No** | `/orquestador/portico-punta-a-punta` la hace completa; sin pantalla |
| Archivos del cliente | **Casi nada** | Solo la plantilla Excel de APU por lote y las fotos de la bitácora |
| IFC | **No** | `motor-estructural` existe, pero está apagado por defecto porque su librería pesa más de 1 GB |
| Lector de estación total (Leica GSI, Topcon RAW, CSV) | **No** | Probado, sin ruta en el API |
| Reglas de abstención de los experimentos | **Casi nada** | 26 no tienen quién las consulte; solo tres motores leen el registro |
| Memoria de la conversación | **No** | Cada pregunta viaja sola |

**Los puentes de territorio y precios sí existen y sí están en el chat, pero como texto.** Falta que ese dato entre como número en un motor, con su origen.

## 2. La pieza que falta: el expediente del proyecto

Conectar cada puente con cada motor sería una maraña. Se conecta todo a un solo lugar, el **expediente**: la lista de datos del proyecto, y cada dato dice de dónde salió.

| Campo | Ejemplo |
|---|---|
| Magnitud | `q_adm_kpa` |
| Valor y unidad | 150 kPa |
| Origen | usuario, archivo, territorio, norma, motor o supuesto |
| Prueba | la frase del usuario, la página del PDF, el código DANE o el cálculo anterior |
| Estado | propuesto o confirmado |

Reglas:
1. **Un motor solo recibe datos del expediente.** El modelo nunca le pasa un número directamente.
2. **Un dato del modelo o de un archivo entra como «propuesto»** y el ingeniero lo confirma.
3. **Si falta un obligatorio, no se calcula:** se pregunta por ese campo, con su nombre y unidad.
4. **Si cambia un dato, se vuelve a calcular** todo lo que depende de él. `dag-proyecto` ya sabe hacerlo.
5. **Las cifras de la respuesta las escribe el código**, no el modelo.

Con esto la compuerta cubre su punto débil: un número inventado no tiene frase, página ni código que lo respalde.

## 3. Etapas

Cada etapa se puede usar sola y no empieza si la anterior no pasó su criterio.

| Etapa | Qué se hace | Criterio para seguir | Necesita de Wilmer |
|---|---|---|---|
| **C0. Contratos** | **Hecho:** los 108 formatos abiertos (#1506) y «verdadero» como número (#1507). Y cada respuesta dice qué supuso o no revisó el motor (#1508); quedan 282 números opcionales sin declarar | Fuzzing A1–A4 sin fallos: **cumplido** | — |
| **C1. Catálogo y expediente** | **Hecho como librería, sin conectar** (`contrato_motor.expediente`). Lista cerrada de motores que el chat puede usar, generada desde el contrato del API; expediente con origen por dato; compuerta en medio. Sin modelo | Ningún cálculo sin origen en todos sus obligatorios | — |
| **C2. Territorio como dato** | **Hecho como librería, sin conectar** (`territorio_expediente`). Coordenada o municipio → Aa, Av, zona, y avisos, dentro del expediente. Regla de Aa y Av en ejecución; las demás siguen en #659 | Municipios de control iguales al Apéndice A-4: **cumplido en los 1.117** | — |
| **C3. Un cálculo desde el chat** | El modelo propone datos citando la frase; la compuerta decide; el código responde. Empieza con 5 motores | Prueba adversarial preregistrada: 0 datos inventados aceptados en 300 casos o más | 30 preguntas reales escritas sin ver el sistema |
| **C4. Memoria del caso** | El expediente sigue vivo entre mensajes: «¿y con 200 kPa?» | Mejora en preguntas cortas sin empeorar las completas | Aprobar qué se guarda |
| **C5. Cadenas** | Encadenar motores en el orden del grafo (sección 4) | Resultado igual al de correr cada motor a mano | Revisar una cadena completa |
| **C6. Presupuesto vivo** | Cantidades del diseño → APU con fecha y fuente; un cambio de sección actualiza el costo | Cantidades iguales a las de la cartilla | Precios que faltan |
| **C7. Archivos** | En el orden de la sección 5 | Extracción medida por campo contra lectura humana | Archivos reales anonimizados |

**El modo observar ya no hace falta para el API.** Al cerrar los contratos, el API mismo rechaza lo incompleto, lo desconocido y los booleanos; observar daría lo mismo. La decisión que queda es cuándo dejar que un modelo proponga datos (C3).

**Los primeros motores de C3** (`catalogo_chat.json`): población, caudales, espectro sísmico, zapata, muro de contención y pilotes. Todos menos el espectro tienen pantalla, así que se puede comparar el chat con el formulario.

**Reglas que el expediente ya hace cumplir:** la capacidad del suelo de una zapata no se reutiliza en un muro; un valor propuesto no reemplaza uno confirmado; cambiar un dato retira los resultados que salieron de él; una unidad distinta se rechaza, no se convierte.

**Lo que el motor resuelve por dentro** cuando un opcional llega vacío, como el rozamiento de la base del muro, está en `supuestos_motor.json` (#1508). El expediente lo trata como los demás supuestos: no calcula hasta que el ingeniero lo acepta por su nombre.

**Lo que aún no ve:** si la frase citada existe. Eso es C3.

## 4. Orden de las cadenas

El grafo de `docs/coherencia_motores.json` declara las salidas de un motor que son entrada de otro (30 entre motores que ya existen, 2027-01-01). **Dos cadenas están probadas de punta a punta**, las dos del edificio. Orden recomendado:

1. **Edificio:** sitio → sismo → pórtico → análisis → cimentación → cartilla → despiece → costo. Casi todo existe en una sola ruta.
2. **Suelo:** exploración → capacidad portante o pilotes → asentamiento → zapata. Los enlaces ya usan los mismos nombres y unidades.
3. **Agua:** población → caudales → conducción o bombeo → golpe de ariete → tarifa. Falta declarar enlaces entre rutas del mismo motor.
4. **Vía:** topografía → curvas → volúmenes → pavimento → costo. Es la menos lista: falta la regla que pasa de varios ensayos de CBR al CBR de diseño del tramo, y ningún motor recibe el espesor del pavimento para costearlo.

Los 34 motores declaran qué reciben y qué entregan (#1520). Quince siguen sin conexión con otro: declarar no inventa enlaces.

### Qué falta para encadenar (#1519), revisado en el código el 2027-01-01

| Requisito | Estado |
|---|---|
| Entradas y salidas declaradas | **Hecho** (#1520), con filtro para magnitudes de igual nombre y distinto significado |
| Versión del resultado atada al código y los datos (#914, #959) | **Hecho** para la cadena del edificio. Cada motor que entre a una cadena debe agregar su código a `_FUENTES` |
| Procedencia del resultado guardado (#891) | **Hecho** al reutilizar un cálculo. En un efecto ya registrado, una versión cambiada se informa como «de otra versión» |
| Saber a qué proyecto pertenece un resultado (#892) | **Falta.** Necesita una columna nueva en la base de producción |
| Cadenas de más de 120 s | **Falta.** La ruta del edificio corre en una sola petición |
| `motor-cargas` como nodo del DAG | **Hecho.** `/proyecto/estructural` acepta `cargas_piso`. Límites: la misma carga en todos los niveles, sin voladizos y sin reducción de carga viva |
| Sismo en la zapata | **Falta.** La zapata de la cadena usa solo carga vertical y lo avisa |
| Código de municipio en vulnerabilidad de vivienda | **Falta.** Recibe el nombre, que no distingue homónimos |
| `/deform` en el inventario | **Falta.** Está en `main.py` y el inventario solo mira los routers |

## 5. Orden de los archivos

De lo exacto a lo incierto:

1. **Excel o CSV** de ensayos SPT, laboratorio y topografía, y archivos de estación total. Lectura exacta; el lector ya existe.
2. **PDF del estudio de suelos con texto.** Cada valor se propone con su página y se confirma.
3. **DXF.** Capas, cotas y áreas; el proyecto ya escribe DXF, falta leer.
4. **IFC.** Geometría y secciones. Requiere un servicio aparte para no cargar la librería en el API, y antes resolver #681: distinguir un dato del modelo de un valor por defecto.
5. **Plano escaneado o foto.** Al final: la visión no tiene validación suficiente. Solo describe, nunca dictamina.

Para todos: tamaño máximo, tipo verificado, aislamiento por usuario, borrado por el dueño y aviso de qué se envía al proveedor del modelo (Ley 1581 de 2012).

## 6. Lo construido que se puede sumar

Del repaso de los 1.153 commits y del trinquete R16 (232 piezas que ninguna ruta alcanza):

| Pieza | Dónde entra |
|---|---|
| Lector de estación total y exportación de replanteo | C7, y cadena de vías |
| Georreferenciación de planos (DXF, IFC, EPSG:9377) | C7 |
| Conversión de unidades y expansión de suelo | C3: el usuario escribe en kg/cm² o PSI |
| Verificador dimensional (#577, apagado) | C3 |
| Memoria de cálculo e informe imprimible | C5 |
| Precios atípicos y recomendador de insumos | C6 |
| Diseño inverso: «¿qué sección cumple al menor costo?» | C5 |
| Topología puntal-tensor (ménsulas, encepados) | Después de C5 |
| Voz del chat | C3, sin cambios: entrega texto |
| Resultados de La Mojana, lluvia y curvas de gasto | C2, como advertencias; nunca como cifras de diseño |

**No se integran todavía:** detector de visión, licuación sin datos de campo completos, y toda hipótesis no confirmada. Estas últimas solo sirven para advertir o abstenerse.

## 7. Riesgos

- **Dato inventado con buen formato.** Es el mayor. Se ataca con el origen obligatorio y con la prueba adversarial de C3. Cero fallos en 300 casos deja un techo cercano a 1 %, no cero.
- **Municipio homónimo o coordenada mal leída.** Se muestra el municipio y se confirma antes de usarlo.
- **Unidades.** Un número sin unidad no entra al expediente.
- **Costo y cupo del modelo.** Un cálculo por chat hace más de una llamada. Se mide en C3 antes de abrirlo a todos.
- **Tiempo.** El API corta a los 120 s; las cadenas largas necesitan ejecutarse por pasos.
- **Responsabilidad.** StructAI orienta; la firma es del ingeniero (Ley 400 de 1997).

## 8. Qué hace falta de Wilmer

1. **30 preguntas reales** con sus datos, y 10 donde falte un dato a propósito, sin ver cómo está hecho el sistema.
2. **Archivos anonimizados:** un estudio de suelos en PDF, un Excel de sondeo, un DXF y un IFC.
3. **Decidir**, con los resultados de C3, si el chat calcula para todos.
4. **Decidir** si se paga el modelo cuando el cupo gratuito no alcance; C3 dará la cifra.
