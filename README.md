<div align="center">

# StructAI

### Razonamiento Verificable de Ingeniería civil: del satélite a la memoria de cálculo

*El lenguaje propone, la ecuación verifica, el ingeniero firma.*

[![Versión](https://img.shields.io/github/v/release/wilmerjoseperezorozco-dev/structai?label=versi%C3%B3n&color=0ea5e9)](https://github.com/wilmerjoseperezorozco-dev/structai/releases)
[![CI](https://github.com/wilmerjoseperezorozco-dev/structai/actions/workflows/ci.yml/badge.svg)](https://github.com/wilmerjoseperezorozco-dev/structai/actions/workflows/ci.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.21851529.svg)](https://doi.org/10.5281/zenodo.21851529)
![Motores](https://img.shields.io/badge/motores%20catalogados-34-b45309)
![Pruebas](https://img.shields.io/badge/pruebas%20de%20motores-3%20724-15803d)
![Hipótesis](https://img.shields.io/badge/hip%C3%B3tesis%20registradas-189-7c3aed)

**[Probar StructAI](https://www.structai.online)** · [Ver un cálculo verificable](examples/README.md) · [Registro de hipótesis](docs/hipotesis/REGISTRO_HIPOTESIS.md) · [Líneas de investigación](docs/LINEAS_DE_INVESTIGACION.md)

</div>

---

StructAI es una plataforma de ingeniería civil desarrollada en Colombia, con una agenda de investigación para Sudamérica. Hace tres cosas que casi nunca aparecen juntas:

1. **Calcula con motores deterministas.** Cada número sale de código con ecuación, unidades, supuestos y el numeral de la norma que lo exige. Nunca sale del modelo de lenguaje.
2. **Sabe cuándo no responder.** Cuando falta un dato, StructAI lo pide en vez de inventarlo, y cuando el método se sale de su rango de validez, lo advierte. Las hipótesis que fallaron dejaron **40 reglas de abstención registradas**. Hoy **3 se aplican en los motores** (caudal regional, licuación con Mw < 7 y R_piso) y el resto está en integración ([#656](https://github.com/wilmerjoseperezorozco-dev/structai/issues/656)).
3. **Investiga el territorio con datos satelitales y abiertos.** Las hipótesis confirmatorias se preregistran antes de mirar los datos y se validan fuera de muestra; las exploratorias y descriptivas se marcan como tales en el registro. Los resultados negativos se publican igual que los positivos.

> **Piloto en producción.** StructAI orienta la evaluación de alternativas y la revisión técnica. La verificación y la firma del diseño corresponden al profesional responsable.

## El mismo sismo, tres pórticos

<p align="center"><img src="docs/img/sismo_tres_porticos.gif" alt="Tres pórticos de concreto de 3, 5 y 8 pisos, dibujados como péndulos de masas, se mueven bajo el registro de El Centro 1940; los pisos con deriva mayor de 1 % se pintan en amarillo" width="860"></p>

Tres pórticos de concreto de 3, 5 y 8 pisos reciben el registro real de El Centro 1940 sin escalar. Cada uno responde a su propio periodo: 0,72 s, 1,24 s y 2,03 s. El de 3 pisos recibe la mayor aceleración, el 58 % de su peso en cortante basal. El de 8 se desplaza más: 238 mm en el techo. Los pisos se pintan de amarillo cuando su deriva pasa el 1 % de la NSR-10 (A.6.4.1).

**Cómo se calculó.** La rigidez sale del motor de análisis de StructAI y se condensa a una masa por piso. La respuesta en el tiempo se integra por Newmark con un amortiguamiento de Rayleigh del 5 %.

**Lo que no es.** Es una respuesta elástica sin R, con pórticos de ejemplo sin muros, así que no es un diseño. Se reproduce con [`scripts/demo/simulacion_sismo.py`](scripts/demo/simulacion_sismo.py) y [`scripts/demo/gif_sismo.py`](scripts/demo/gif_sismo.py).

## Del satélite a la memoria de cálculo

```mermaid
flowchart LR
    S["🛰️ Satélite y datos abiertos<br/>CHIRPS · Copernicus DEM 30 m · ALOS<br/>Sentinel-1 · ESA WorldCover<br/>SGC · IDEAM · UNGRD · IGAC"] --> H["📝 Hipótesis<br/>preregistrada"]
    H --> V{"Validación<br/>fuera de muestra"}
    V -- "se confirma" --> G["⚙️ Se gradúa<br/>motor o indicador"]
    V -- "falla" --> R["🛑 Regla de abstención<br/>StructAI aprende a decir que no"]
    G --> M["📄 Respuesta con numeral,<br/>ecuación y supuestos"]
    R --> M
    M --> I["👷 El ingeniero<br/>revisa y firma"]
```

Los dos marcos que sostienen el proyecto:
- **RVI, Razonamiento Verificable de Ingeniería:** motores que citan su numeral, responden con la norma del país correcto y piden el dato que falta.
- **DVT, Descubrimiento Verificable del Territorio:** hipótesis sobre el territorio que se gradúan como motores si se confirman. Si fallan, se convierten en reglas que limitan lo que StructAI puede afirmar.

[Identidad](docs/IDENTIDAD_RVI.md) · [Protocolo de Graduación](docs/hipotesis/PROTOCOLO_GRADUACION.md) · [Marco metodológico](docs/investigacion/marco_metodologico_StructAI.md)

## Hallazgos que se pueden reproducir

Este es un subconjunto del [registro central](docs/hipotesis/REGISTRO_HIPOTESIS.md), que lleva 189 hipótesis evaluadas:
- 83 confirmadas;
- 53 no confirmadas;
- 10 con evidencia en contra;
- las demás 43: 16 no concluyentes, 8 descriptivas, 8 exploratorias, 8 no evaluables, 3 de validación.

Cada fila enlaza su protocolo, sus datos y su resultado.

| Pregunta | Resultado | Lectura honesta |
|---|---|---|
| ¿Se puede saber **a mano**, antes de modelar, si un diafragma rígido es un mal supuesto? (teoría E) | Un indicador de rigidez relativa losa–muro, `R_piso`, logra **AUC 0,951** en plantas regulares y no es inferior a la norma con modelo semirrígido | Corroborada solo en **forma débil**. En plantas irregulares con muros asimétricos **falla** (AUC 0,571), así que el motor se abstiene en ellas. [Resultados](packages/motor-analisis/validacion/RESULTADOS_TEORIA_E.md) |
| ¿El motor de licuación detecta los casos reales? | Contra la base internacional NGL, **sensibilidad 0,965** [0,93; 1,00] | Especificidad baja (0,14): es conservador y da muchas falsas alarmas. Por debajo de Mw 7 no está medido. [Resultados](docs/memoria_calculo/RESULTADOS_330_LICUACION_V2_NGL.md) |
| ¿La lluvia satelital (CHIRPS) anticipa los movimientos en masa? | La lluvia acumulada de 5 días da **AUC 0,775** | Detecta el 93 % de los días con evento, pero con 68 % de falsas alarmas. Sirve para tamizar, no para alertas. [Resultados](scripts/satelite/RESULTADOS_UMBRALES_Y_FORMULAS.md) |
| ¿Se puede estimar la creciente en un sitio sin aforo? | Validación ciega en **257 estaciones**: factor de error típico 1,81 y cobertura del IC90 de 0,88 | **En revisión:** 48 de esas cuencas no cuadran con la lluvia que reciben, la mayoría por un área mal medida. Al corregirlas el intervalo se estrecha, pero cubre 84 % de las estaciones aparte y se exigía 85 %, así que el motor no cambia y lo advierte. [Corrección](docs/investigacion/RESULTADOS_CUENCAS_NACIONALES.md) · [Hallazgo](docs/investigacion/RESULTADOS_IC90_REGIONAL.md) · [Resultados](scripts/hidro/RESULTADOS_REGIONALIZACION_CAUDALES.md) |
| ¿Sirve la susceptibilidad a movimientos en masa por municipio? | AUC 0,775 con pesos de evidencia; 0,830 con cobertura y *gradient boosting* | En el Caribe, el modelo completo **no supera** a la pendiente sola |
| ¿Están calibradas las crecientes de diseño de cada estación del IDEAM? | **No.** El 44 % de las estaciones muestra tendencia | Por eso no se usa como base de diseño |

**Lo que se descartó también se publica.** Una teoría completa sobre datos territoriales (la "teoría A") se evaluó, falló una de sus dos predicciones y quedó **archivada sin reformularla**. [Teorías candidatas](docs/investigacion/TEORIAS_CANDIDATAS.md)

### En curso: ¿las reglas verificables reducen los errores peligrosos de un LLM?

Es un experimento controlado con cuatro brazos. Todos usan el mismo modelo y la misma temperatura, y responden 103 tareas con 3 réplicas: **1236 corridas**.

| Brazo | Qué tiene |
|---|---|
| A | StructAI completo |
| AR | Los mismos motores sin reglas |
| B | Solo Python |
| C | Python más autorrevisión doble |

Las respuestas las califica un juez de otra familia de modelos, auditado a ciegas por un humano (κ ≥ 0,6). El preregistro y los hashes del banco se congelaron **antes** de la primera corrida, y la predicción escrita admite que la hipótesis principal podría no cumplirse. [Preregistro](docs/evaluacion/PREREGISTRO_EXPERIMENTO_648.md) · [Arnés y calificador](scripts/evaluacion/experimento_648/README.md)

## Un cálculo que puedes verificar

Para una cubierta en zona 3 con viento de **28 m/s** y exposición **C**, el ejemplo del repositorio obtiene una presión neta de succión de **−954,5 Pa**. La respuesta registra el método de la **NSR-10 B.6.5** y los supuestos de entrada, y se contrasta con una referencia independiente. [Ver el caso, sus entradas y resultados esperados](examples/viento-fema-p55-8-7/README.md)

## Qué puedes hacer

| Decisión | Qué ofrece StructAI |
|---|---|
| **Evaluar un diseño** | Motores para estructuras, geotecnia, agua, vías, viento, incendios, topografía y presupuestos. [Catálogo](#catálogo-de-motores) |
| **Consultar norma y territorio** | Referencias a capítulos y numerales, amenaza sísmica por municipio, datos oficiales del sitio y límites de cobertura. En agua y saneamiento, la referencia es el RAS adoptado mediante la **Resolución 0330 de 2017 y sus modificaciones aplicables**. [Datos disponibles en vivo](https://ilofixetp2wmovcv7lo45v7ww40hqpvy.lambda-url.us-east-2.on.aws/data-status) · [RAS de Minvivienda](https://minvivienda.gov.co/reglamento-tecnico-del-sector-de-agua-potable-y-saneamiento-basico-ras/documento-compilatorio-resoluciones-330-de-2017-y-799-de-2021) |
| **Reproducir una investigación** | Hipótesis, protocolos preregistrados, manifiestos con SHA-256 de los datos y resultados, incluidos los negativos. [Líneas de investigación](docs/LINEAS_DE_INVESTIGACION.md) |

## Cobertura por país

| País | Alcance documentado |
|---|---|
| **Colombia** | Base operativa. El catálogo detalla la normativa, los métodos y el estado de cada motor. |
| **Perú y Ecuador** | Investigación regional sobre fuentes nacionales y su posible uso en estudios de amenazas e hidrología. [Fuentes, avances y brechas](docs/F1_VERIFICACION_FUENTES_PERU_ECUADOR_2026-11.md) |

[Contrato de la API](docs/api/ENDPOINTS.md) · [Alcance y límites](#lo-que-todavía-no-es)

## Catálogo de motores

La tabla se genera desde [`docs/motores.json`](docs/motores.json) y el código, y el CI falla si se desactualiza. Cada motor tiene su ficha con endpoints, pruebas y límites conocidos.

<!-- catalogo-motores:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

| Motor | Normas y métodos | Endpoints | Contrato `ResultadoMotor` | Pruebas | Estado |
|---|---|---:|:---:|---:|---|
| [Acero formado en frío](packages/motor-acero-frio/README.md) | NSR-10 Título F.4 | 9 | sí | 78 | con endpoint |
| [Columnas multimaterial (compresión axial)](packages/motor-columnas/README.md) | NSR-10 F.2.5; NSR-10 F.2.9.2.2; NSR-10 G.4.3; NSR-10 G.12.9.2; NSR-10 C.10.10; NSR-10 B.2.3 y B.2.4 | 0 | sí | 56 | sin endpoint |
| [Análisis estructural matricial](packages/motor-analisis/README.md) | NSR-10 Título A (FHE, derivas); NSR-10 Título B (combinaciones); Trabajos virtuales, Castigliano y método de las fuerzas (análisis estructural lineal); NSR-10 B.2.4.2 (combinaciones gravitacionales de las cargas tributarias) | 10 | sí | 185 | con endpoint |
| [Análisis de precios unitarios](packages/motor-apu/README.md) | Catálogo de precios StructAI 2026 (Barranquilla) | 7 | sí | 127 | con endpoint |
| [AquAI — acueducto y alcantarillado](packages/motor-aquai/README.md) | Resolución 0330 de 2017 (reemplazó al RAS 2000); Metodología tarifaria CRA | 20 | sí | 233 | con endpoint |
| [Concreto reforzado y excavación](packages/motor-concreto/README.md) | NSR-10 Título C; NSR-10 Título H | 24 | sí | 768 | con endpoint |
| [Deformación y pandeo](packages/motor-deformacion/README.md) | Mecánica de materiales (Euler-Bernoulli, Euler, Johnson) | 1 | sí | 91 | con endpoint |
| [Motor estructural (BIM)](packages/motor-estructural/README.md) | NSR-10 | 0 | sí | 47 | apagado en producción |
| [Exploración geotécnica](packages/motor-exploracion/README.md) | NSR-10 Título H.3 | 2 | sí | 34 | con endpoint |
| [GeoPot — laboratorio y sísmica](packages/motor-geopot/README.md) | NSR-10 Título A, Apéndice A-4 (zonificación por municipio); ACI 318; NTC 174; ASTM / INV E | 17 | sí | 207 | con endpoint |
| [Cimentaciones superficiales](packages/motor-geotecnia/README.md) | NSR-10 Título H.4 | 8 | sí | 208 | con endpoint |
| [Gerencia de obra](packages/motor-gerencia/README.md) | PMI, Practice Standard for Earned Value Management; Ley 51 de 1983 (festivos) | 17 | sí | 95 | con endpoint |
| [Protección contra incendios](packages/motor-incendios/README.md) | NSR-10 Títulos J y K; Parámetros NFPA (solo valores numéricos) | 1 | sí | 131 | con endpoint |
| [Potencial de licuación](packages/motor-licuacion/README.md) | NSR-10 Título H; Procedimiento simplificado NCEER con SPT; LPI de Iwasaki | 2 | sí | 94 | con endpoint |
| [Cimentaciones profundas](packages/motor-pilotes/README.md) | NSR-10 Título H.4.4 y H.4.7; CCP-14 §10.7 | 3 | sí | 93 | con endpoint |
| [Redes hidráulicas](packages/motor-redes/README.md) | Resolución 0330 de 2017 | 4 | sí | 125 | con endpoint |
| [TopoVía — topografía vial](packages/motor-topovia/README.md) | Topografía clásica (poligonales, áreas medias, Brückner); MAGNA-SIRGAS / IGAC; INVIAS; AASHTO-93 | 4 | sí | 53 | con endpoint |
| [Diseño vial INVIAS](packages/motor-vias/README.md) | INVIAS 2008; AASHTO-93; NTC de materiales | 20 | sí | 119 | con endpoint |
| [Cargas de viento](packages/motor-viento/README.md) | NSR-10 Título B.6 | 2 | sí | 39 | con endpoint |
| [Vulnerabilidad de vivienda](packages/motor-vulnerabilidad-vivienda/README.md) | NSR-10 Título E; AIS (2004), manual de evaluación de vivienda | 3 | sí | 21 | con endpoint |
| [Priorización de vivienda](packages/motor-priorizacion/README.md) | Sin norma que fije el método (literatura de carteras de reforzamiento) | 2 | sí | 52 | con endpoint |
| [Escombros y plantas de trituración](packages/motor-escombros/README.md) | Res. 0472 de 2017 modificada por la Res. 1257 de 2021; Ley 1968 de 2019 (asbesto) | 2 | sí | 21 | con endpoint |
| [Geometría (ángulos, triángulos, semejanza y componentes)](packages/motor-geometria/README.md) | Geometría y trigonometría plana: ley de senos, ley de cosenos, ley de tangentes, Mollweide, Herón; 360° = 400 gon = 2π rad | 4 | sí | 29 | con endpoint |
| [Estática (cuerpos rígidos, armaduras, cables, secciones y fricción)](packages/motor-estatica/README.md) | Estática de cuerpos rígidos (ΣF = 0, ΣM = 0, plano y espacio); método de las secciones y de los nudos (planos y espaciales); teorema general del cable; ejes paralelos; fricción de Coulomb | 7 | sí | 62 | con endpoint |
| [Dinámica estructural (1 GDL)](packages/motor-dinamica/README.md) | Dinámica estructural de 1 GDL: m·ü + c·u̇ + k·u = p(t), integral de Duhamel, Newmark; fundamento del espectro NSR-10 A.2 y del análisis modal; NSR-10 A.2.6 (A.2.6-1 a A.2.6-6) para la comparación del espectro | 7 | sí | 50 | con endpoint |
| [Mecánica de fluidos (hidrostática, energía, tuberías, medidores y similitud)](packages/motor-fluidos/README.md) | Mecánica de fluidos elemental: p = p₀ + ρgh, F = (Δp₀ + ρgh̄)A, y_CP = h̄ + ρgI_G/F, Q = Av, ecuación de energía con h_L, ΣF = ṁ(V₂ − V₁); IAPWS SR6-08(2011), SR1-86(1992) y R1-76(2014); Teorema π de Buckingham; similitud de Froude y Reynolds; Darcy-Weisbach, Colebrook-White, Swamee-Jain, Hazen-Williams; Torricelli, Francis y Cipolletti; Arquímedes y metacentro (GM = KB + BM − KG), equilibrio relativo en tanques acelerados | 19 | sí | 43 | con endpoint |
| [Mecánica de suelos (fases, esfuerzos, flujo, empujes, consolidación y resistencia)](packages/motor-suelos/README.md) | Mecánica de suelos elemental: n = e/(1+e), S·e = w·Gs, γd = Gs·γw/(1+e), σ′ = σv − u (Terzaghi); Darcy, ecuación de Laplace y levantamiento de Terzaghi; Rankine, Coulomb, Jaky y Mononobe-Okabe; Consolidación de Terzaghi, Skempton y Mohr-Coulomb | 10 | sí | 54 | con endpoint |
| [Resistencia de materiales (axial, torsión, flexión, esfuerzos y falla)](packages/motor-resistencia/README.md) | Mecánica de sólidos elástica lineal: σ = N/A, δ = NL/EA + αΔTL, τ = Tr/J, Bredt, Navier, VQ/Ib, Mohr, Tresca, von Mises, Rankine, Coulomb-Mohr, pr/t; NSR-10 F.2.3.2, F.2.5.1–F.2.5.3, F.2.21.2.3, C.10.10.1, C.10.10.6.3, C.10.10.7.2; Comentario AISC 360 Tabla C-A-7.1 y ecuaciones del nomograma | 9 | sí | 59 | con endpoint |
| [Modelos numéricos (siete familias)](packages/motor-numerico/README.md) | — | 2 | sí | 21 | con endpoint |
| [Edificaciones existentes (NSR-10 A.10)](packages/motor-existentes/README.md) | NSR-10 Capítulo A.10 (A.10.2.2, A.10.4, A.10.9.2) | 1 | sí | 19 | con endpoint |
| [Avalúo de cargas](packages/motor-cargas/README.md) | NSR-10 Título B, capítulos B.2.4, B.3 y B.4 | 3 | sí | 30 | con endpoint |
| [Optimización topológica 2D (SIMP)](packages/motor-topologia/README.md) | NSR-10 Apéndice C-A (C-A.2.2, C-A.2.5, C-A.3, C-A.4.1, C-A.4.3 y C-A.5); NSR-10 C.12.2 y C.12.5 (anclaje de tensores); NSR-10 C.11.8 y C.15.5.3 (solo en el catálogo) | 0 | no | 65 | sin endpoint |
| [Orquestador y diseño inverso](packages/orquestador/README.md) | NSR-10 (vía los motores que encadena) | 7 | sí | 365 | con endpoint |
| [Grafo del proyecto](packages/dag-proyecto/README.md) | No aplica (infraestructura de trazabilidad) | 2 | sí | 50 | con endpoint |

34 motores; 33 entregan el contrato uniforme. Los límites conocidos de cada uno están en su ficha y en [`docs/motores.json`](docs/motores.json).

<!-- catalogo-motores:fin -->

Cómo se conectan los motores entre sí (qué magnitud produce uno y consume otro): [`MATRIZ_COHERENCIA.md`](docs/MATRIZ_COHERENCIA.md). Qué está medido contra producción: [`REGISTRO_MOTORES.md`](docs/REGISTRO_MOTORES.md).

## Cómo está construido

```mermaid
flowchart LR
    W["Web<br/>Next.js 15 · PWA<br/>(Vercel)"] --> A["API FastAPI<br/>(AWS Lambda, contenedor)"]
    A --> M["25 motores deterministas<br/>contrato ResultadoMotor"]
    A --> R["Consulta normativa<br/>embeddings locales + pgvector + LLM"]
    A --> D["Datos abiertos<br/>SGC · IGAC · IDEAM · UNGRD · Apéndice A-4"]
    M --> AB["Reglas de abstención<br/>(registro de hipótesis)"]
```

| Capa | Qué usa |
|---|---|
| API | FastAPI · Pydantic 2 · slowapi (límite de tasa) · Supabase Auth (JWT) |
| Recuperación y síntesis | sentence-transformers (`paraphrase-multilingual-MiniLM-L12-v2`, local) · re-ranking · Groq |
| Cálculo | numpy · scipy · motores propios con el contrato `ResultadoMotor` |
| Datos territoriales | CHIRPS · Copernicus DEM · ALOS · Sentinel-1 · ESA WorldCover · rasterio/GDAL |
| Reportes | reportlab (memorias en PDF) · openpyxl |
| Web | Next.js 15 · React 18 · TypeScript · Tailwind |
| Calidad | GitHub Actions: pruebas por motor, contrato OpenAPI con trinquete, catálogo, gitleaks · Sentry |
| Infraestructura | AWS Lambda (imagen de contenedor) · Vercel · Supabase |

Licencias de las dependencias: [`LICENCIAS_DEPENDENCIAS.md`](docs/LICENCIAS_DEPENDENCIAS.md). Arquitectura completa: [`DETALLE_TECNICO.md`](docs/DETALLE_TECNICO.md).

## Dónde encaja

Hay plataformas con IA para ingeniería estructural y normativa:
- asistentes que citan códigos (Eurocódigo, IBC/ASCE);
- calculadoras de elementos con fórmulas visibles;
- copilotos que extraen datos de planos.

StructAI no compite en alcance con ellas. Su diferencia es reunir **en un solo lugar el contexto colombiano completo** (NSR-10, Res. 0330, INVIAS y precios), la **investigación preregistrada del territorio** y **reglas de abstención** que salen de esa investigación. [Análisis comparativo](docs/comparacion.md)

## Qué se mide, y con qué límites

| Indicador (consulta normativa) | Resultado | Lectura honesta |
|---|---|---|
| Fidelidad / relevancia (RAGAS, n = 278) | 0,750 / 0,773 | El 28 % de las evaluaciones del juez fallaron por *timeout*, así que no se pueden afirmar mejoras ni caídas finas |
| Citas con soporte en el contexto | 88,2 % (239 de 271) | Verificación léxica, sin LLM |
| Proxy de alucinación numérica | 15,4 % (IC95 % 11,5–20,5) | Es una cota de cifras sin respaldo en el contexto, no una tasa de error |
| Recall@10 de recuperación | 0,69 (IC amplio) | Solapamiento léxico validado contra RAGAS (ρ = 0,59) |

Métodos e intervalos: [`PROTOCOLO_METRICAS_SIN_LLM.md`](scripts/evaluacion/PROTOCOLO_METRICAS_SIN_LLM.md). Madurez por subsistema (TRL autoevaluado, sin revisión externa): [`MATRIZ_MADUREZ.md`](docs/MATRIZ_MADUREZ.md).

## Lo que todavía no es

- **Es un piloto, sin clientes ni cifras de uso.** No se publican números de usuarios porque el repositorio no los mide.
- **No sustituye al ingeniero.** Los valores de los motores salen siempre de código determinista, nunca del modelo de lenguaje, y cada resultado lleva el aviso de responsabilidad profesional.
- **"Verificable" no es "validado".** Que un cálculo se pueda revisar no lo valida. Falta la revisión técnica independiente de la extracción normativa por un ingeniero estructural externo.
- **La cobertura normativa es parcial.** Los Títulos A y B de la NSR-10 tienen cierre literal parcial: A 45,6 % y B 41,9 % de los numerales auditados. [`fuentes-normativas.md`](docs/fuentes-normativas.md)
- **Ningún motor cumple aún las cuatro condiciones de «medido a producción».** [`REGLAS_MOTORES_DE_CALCULO.md`](docs/REGLAS_MOTORES_DE_CALCULO.md)
- **Los precios tienen fecha de carga, no de mercado.** El catálogo de APU es de Barranquilla; otras ciudades requieren ajuste.
- **La primera consulta tras un rato sin uso tarda unos 18 s** mientras arranca el contenedor.

## Desarrollo local

```bash
cd apps/web && npm install && npm run dev                                    # web
cd apps/api && pip install -r requirements.txt && uvicorn main:app --reload  # API
cd packages/motor-<nombre> && pip install -r requirements.txt && pytest tests/ -q   # un motor
python scripts/inventario/catalogo_motores.py --verificar                    # catálogo y fichas al día
python scripts/inventario/contrato_api.py --verificar                        # contrato de la API al día
```

Principios, responsabilidades y datos: [`CONSTITUCION.md`](CONSTITUCION.md). Cómo participar y convenciones: [`CONTRIBUTING.md`](CONTRIBUTING.md). Conducta de la comunidad: [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md). Reglas para agentes de IA: [`AGENTS.md`](AGENTS.md). Seguridad: [`SECURITY.md`](SECURITY.md).

## Versiones, cita y licencia

El flujo es `commit` → `issue` → `milestone` por fase → `tag` y `release` por versión estable; `master` siempre es estable. [Releases](https://github.com/wilmerjoseperezorozco-dev/structai/releases) · [`CHANGELOG.md`](CHANGELOG.md) · [Política de versiones](docs/VERSIONES.md)

Se buscan alianzas con universidades, gremios y cámaras de comercio, sobre todo para la revisión técnica independiente: [`contacto-institucional.md`](docs/contacto-institucional.md). Los programas de ingeniería civil tienen acceso educativo gratuito. Para citar, usa el DOI de arriba o [`CITATION.cff`](CITATION.cff).

Propiedad de Wilmer José Pérez Orozco, ver [`LICENSE`](LICENSE). Es un repositorio público con fines de demostración técnica, portafolio y colaboración académica; no es software de código abierto.
