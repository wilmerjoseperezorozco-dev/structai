# Entidades que publican datos útiles para ingeniería civil y StructAI (#332, ampliación del 2026-12-02)

Esto amplía `INVENTARIO_DATOS_ABIERTOS_332.md` (tabla por conjunto, con licencias verificadas) e `INVENTARIO_DATOS_COLOMBIA.md`. Aquí la unidad es la **entidad**: qué publica, si se puede usar y para qué issue sirve. Nada se descargó; cada uso sigue las reglas de siempre (preguntar antes de descargar, licencia comercial, sin datos personales, solo agregados).

Estado: **U** = ya se usa · **A** = abierto y verificado en la web, falta revisar la licencia exacta del conjunto · **V** = existe, sin verificar su formato o su licencia · **R** = restringido (pago, autorización o uso comercial prohibido).

## 1. Conteo

| Grupo | Entidades | Usadas (U) | Nuevas en este documento |
|---|---:|---:|---:|
| Gobierno nacional y organismos de control | 26 | 13 | 13 |
| Distritos y ciudades | 6 | 1 (Barranquilla, por POT) | 5 |
| Gremios y empresas privadas | 8 | 0 | 8 |
| Fuentes internacionales abiertas | 9 | 5 | 4 |
| **Total** | **49** | **19** | **30** |

De las 30 nuevas, **6 son restringidas (R)**: Banco de la República para uso comercial, Camacol (Coordenada Urbana), CCI, Asocreto/ANDI/Fedesarrollo como datos, Galería Inmobiliaria y Legis. Las otras 24 son abiertas o por verificar.

Las 19 que ya se usan o ya tienen un inventario verificado son:

| Tipo | Entidades |
|---|---|
| Colombianas | Aerocivil, SGC, IDEAM, DANE, IGAC, SNR, Colombia Compra Eficiente (SECOP), UNGRD, INVIAS, ANI, XM, UPME, ANM, IDE de Barranquilla |
| Internacionales | CHIRPS, NGL, Copernicus DEM y SRTM, ESA WorldCover, USGS |

## 2. Entidades nuevas

### 2.1 Gobierno nacional y organismos de control

| Entidad | Qué publica que nos sirve | Estado | Para qué (issue) |
|---|---|---|---|
| **DIAN** | Bases estadísticas de importaciones y exportaciones desde 2001, gratis, y un tablero COMEX con los últimos 10 años (desde 2025 reemplaza boletines y anexos) | A (falta confirmar el nivel de subpartida y la licencia) | Precio CIF por kg importado de acero (cap. 72), cemento (2523), asfalto (2715) y resina de PVC (3904) como **variable líder** de los precios locales: #247–#250 |
| **DANE** (operaciones que aún no usamos) | Censo de Edificaciones (CEED, trimestral, microdatos anonimizados 2007–2026: obras en proceso, **paralizadas** y culminadas, por uso y estrato), ELIC (licencias), Estadísticas de Cemento Gris y Concreto Premezclado, IPP, FIVI e importaciones (IMPO, tomadas de la DIAN) | A (DANE: solo investigación, según nuestra regla) | Obras paralizadas: #433 y #434. Cemento y concreto despachados: #248. Demanda por ciudad: #325 |
| **Superservicios (SUI)** | Consumo facturado de acueducto por estrato y municipio (boletines semestrales, 880 prestadores en 790 municipios, 29,5 % imputado) e informes sectoriales | V (no se encontró un conjunto en datos.gov.co; hay un borrador de resolución de datos abiertos del SUI solo para energía y gas) | Dotación de diseño frente al consumo real: **#435** |
| **Supersociedades** | Estados financieros de empresas desde 1995 (descarga masiva, SIIS) y reportes del sector construcción (CIIU F4111/F4112) | A (portal de datos abiertos; licencia por verificar) | Salud financiera del sector y quiebras de constructoras como predictor de obras abandonadas, **solo en agregados**: #206, #433 |
| **DNP** | MapaInversiones (avance físico y financiero por BPIN), SUIFP-SGR y el archivo ANDA | V (no se confirmó la exportación masiva) | Cadena proceso → contrato → proyecto: #220, #202. Avance físico frente al pagado: #290 |
| **Contraloría General** | Registro Nacional de Obras Civiles Inconclusas («elefantes blancos»), consultable en ControlApp; diagnósticos con cifras por sector y departamento | V (prensa citó una base oficial; no se encontró descarga abierta) | **Verdad de terreno** para el riesgo de obra abandonada (#206, #433) y para la interventoría (#290) |
| **Superfinanciera** | TRM oficial (en datos.gov.co, por verificar) | V | Sustituye la serie del Banco de la República, que está restringida (ver abajo): #247, #250 |
| **Banco de la República** | Series de TRM, tasas e inflación, y series históricas | **R**: el aviso legal (26-nov-2025) prohíbe el uso comercial sin autorización previa, salvo lo publicado en el portal de datos abiertos del Gobierno | No usar en producto; usar la TRM de la Superfinanciera o del portal de datos abiertos |
| **DIMAR / CIOH / CECOLDO** | Mareógrafos y datos oceanográficos del Caribe y el Pacífico | V (CECOLDO administra los datos; series cortas y sin referencia geodésica del nivel medio del mar en el Caribe, según la literatura) | Nivel del mar: **#432**; obras costeras: #239 |
| **INVEMAR** | Datos marinos y costeros (vía SiB Colombia) | V | Cs de cloruros y línea de costa: **#431**; #239 |
| **MinVivienda / Fonvivienda** | Subsidios y proyectos VIS/VIP | V | Vivienda: #375 y #381 |
| **ANLA** | Licencias ambientales de proyectos | V | Plazos de licenciamiento como riesgo de cronograma: #145 |
| **CRA** | Regulación y tarifas de agua | V | Costo de operación de PTAP y PTAR: #236 |
| **Cormagdalena** | Navegabilidad y dragado del río Magdalena | V | #245 |

### 2.2 Distritos y ciudades

| Entidad | Qué publica | Estado | Para qué |
|---|---|---|---|
| **Catastro Bogotá** (Datos Abiertos Bogotá, IDECA) | Capas de lote, construcción, manzana y sector; la base catastral 2024 tiene más atributos | **A, con licencia CC BY 4.0** (adoptada por resolución de 2019); falta confirmar si la capa de construcción trae año o vetustez | Cohortes de código sísmico: **#437** (F0) |
| IDU Bogotá | Visor de precios de APU urbanos | V (#204) | #204 |
| Medellín, Cali, Cartagena (portales de datos abiertos) | POT, licencias, catastro | V | #325, #437 |

### 2.3 Gremios y privados

| Entidad | Qué publica | Estado | Uso permitido |
|---|---|---|---|
| **Camacol** | Coordenada Urbana: censo georreferenciado de proyectos, lanzamientos, ventas e iniciaciones | **R**: suscripción paga; solo las cifras agregadas que publica Camacol son públicas. Bogotá cambió su fuente oficial de oferta y ventas a Coordenada Urbana (dic-2025) | Citar cifras agregadas publicadas, con fuente. Si algún día hay convenio académico (CUC), se negocia la licencia; **nunca se extrae de la plataforma sin contrato** |
| **Fasecolda** (RL Datos) | Accidentalidad laboral por actividad económica: construcción con 67.596 accidentes en 2023 (≈ 12 % del país), según el boletín del CCS | V (informes; tablas descargables por verificar) | Seguridad y salud en el trabajo en obra (#197), costo de la seguridad en el AIU (#196) |
| Cámara Colombiana de la Infraestructura (CCI) | Informes del sector | R (informes con derechos) | Solo citar |
| Asocreto, ANDI, Fedesarrollo | Estudios del sector | R | Solo citar |
| Galería Inmobiliaria | Mercado de vivienda nueva | R (pago) | No usar |
| Legis (bases de precios de construcción) | Precios y APU | R (pago) | No usar sin licencia |

### 2.4 Internacionales abiertas

| Fuente | Qué publica | Licencia | Para qué |
|---|---|---|---|
| **GHSL (JRC / Copernicus)** | Superficie construida global 1975–2030 cada 5 años (GHS-BUILT-S R2023A), a 10, 100 y 1.000 m | **CC BY 4.0** (verificada); las proyecciones R2025A a 2100 están sin verificar | Proxy de la **edad de la huella urbana** si catastro no trae año: **#437** |
| **UHSLC** (Universidad de Hawái) | Series de nivel del mar con control de calidad (Cartagena, Riohacha, Santa Marta…) | Por verificar | **#432** |
| Google Open Buildings | Huellas de edificios | Por verificar (hay versiones CC BY 4.0 y ODbL) | #437 y #388; si resulta ODbL, decidir caso por caso |
| OpenStreetMap | Vías, edificios | **ODbL** (obliga a compartir la base derivada) | Decidir caso por caso |

## 3. Hipótesis nuevas que salen de estos cruces (no preregistradas)

| Id | Cruce | Pregunta |
|---|---|---|
| H-G | DIAN × precios INVIAS/IAD | ¿El precio CIF del acero importado anticipa en 1 a 3 meses el precio local del acero de refuerzo, mejor que la TRM sola? Si sí, entra como variable líder en #247 |
| H-H | Supersociedades × Contraloría × SECOP | ¿Las obras públicas cuyo contratista entró en insolvencia o pérdidas en el año del contrato terminan con más frecuencia como inconclusas? Solo agregados por clase de obra |
| H-I | DANE CEED × SECOP × ciclo económico | ¿La tasa de obras paralizadas del CEED sube con las adiciones de plazo de SECOP? ¿Es un mismo factor común (financiación) en obra privada y pública? |
| H-J | Fasecolda × tipo de obra | ¿La accidentalidad en construcción cambia con el ciclo de licencias (más obra → más accidentes por trabajador nuevo)? Solo con tablas oficiales agregadas |

## 4. Fuentes de la búsqueda (2026-12-02)

- DIAN, estadísticas de comercio exterior: https://www.dian.gov.co/dian/cifras/Paginas/EstadisticasComEx.aspx y bases estadísticas: https://www.dian.gov.co/dian/cifras/Paginas/Bases-Estadisticas-de-Comercio-Exterior-Importaciones-y-Exportaciones.aspx
- Camacol, «Qué es Coordenada Urbana»: https://camacol.co/sites/default/files/2024-10/Que_es_Coordenada_Urbana.pdf
- DANE CEED: https://www.dane.gov.co/index.php/estadisticas-por-tema-2/construccion/censo-de-edificaciones y metodología V11: https://www.dane.gov.co/files/operaciones/CEED/DSO-CEED-MET-001_V11.pdf
- GHSL en el registro de AWS (licencia CC BY 4.0): https://registry.opendata.aws/ghs-built-s/
- Base catastral de Bogotá 2024: https://bogota.gov.co/mi-ciudad/hacienda/base-de-datos-catastral-de-bogota-de-2024-conocela
- Contraloría, obras inconclusas (prensa): https://www.portafolio.co/economia/infraestructura/obras-abandonadas-suman-15-2-billones-de-pesos-segun-la-contraloria-585788
- Superservicios, boletín de consumo de acueducto del II semestre de 2025: https://www.superservicios.gov.co/sites/default/files/inline-files/Boletin-seguimiento-comportamiento-consumos-acueducto-II-semestre-2025.pdf
- Supersociedades, datos abiertos: https://www.supersociedades.gov.co/datos-abiertos
- DNP, Mapa de Inversiones: https://dnp.gov.co/LaEntidad_/subdireccion-general-inversiones-seguimiento-evaluacion/direccion-proyectos-informacion-para-inversion-publica/Paginas/mapa-de-inversion.aspx
- Fasecolda vía el observatorio del CCS: https://ccs.org.co/observatorio/assets/boletin_fasecolda/66632a9c6553b.pdf
- DIMAR, manual de información oceanográfica: https://www.dimar.mil.co/sites/default/files/noticias/PDFA_E1_MAN_013_Manual_Metodologico_de_la_Informacion_Oceanografica_y_de_Metereologia_Marina_v3.pdf
- Banco de la República, aviso legal: https://banrep.gov.co/node/24389
