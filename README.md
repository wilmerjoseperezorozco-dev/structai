# StructAI

**Ingeniería civil para decisiones inteligentes**

Evalúa alternativas de diseño, consulta requisitos técnicos y caracteriza el sitio de una obra. StructAI reúne motores de cálculo, normativa trazable y datos del territorio. Cada resultado de un motor con contrato muestra las ecuaciones, unidades, supuestos y referencias que permiten revisar el cálculo.

**Desarrollada en Colombia, con una agenda de investigación para Sudamérica.**

**Ingeniería Verificable: RVI + DVT.** *El lenguaje propone, la ecuación verifica, el ingeniero firma.* El **Razonamiento Verificable de Ingeniería (RVI)** calcula con motores deterministas que citan su numeral y su ecuación, responde con la norma del país correcto y pide el dato que falta en vez de inventarlo. El **Descubrimiento Verificable del Territorio (DVT)** plantea hipótesis preregistradas con datos satelitales y abiertos: las confirmadas se gradúan como motores y las que fallan enseñan a StructAI a decir que no. [Identidad](docs/IDENTIDAD_RVI.md) · [Registro de hipótesis](docs/hipotesis/REGISTRO_HIPOTESIS.md) · [Protocolo de Graduación](docs/hipotesis/PROTOCOLO_GRADUACION.md)

**[Probar StructAI](https://www.structai.online)** · [Ver un cálculo verificable](examples/README.md) · [Explorar la investigación](docs/LINEAS_DE_INVESTIGACION.md)

## Un cálculo que puedes verificar

Para una cubierta en zona 3 con viento de **28 m/s** y exposición **C**, el ejemplo del repositorio obtiene una presión neta de succión de **−954,5 Pa**. La respuesta registra el método de la **NSR-10 B.6.5** y los supuestos de entrada. El caso incluye una referencia independiente con la que se contrasta la implementación.

[Ver el caso, sus entradas y resultados esperados](examples/viento-fema-p55-8-7/README.md)

## Qué puedes hacer

| Decisión | Qué ofrece StructAI |
|---|---|
| **Evaluar un diseño** | Motores para estructuras, geotecnia, agua, vías, viento, topografía y presupuestos. [Catálogo y alcance de cada motor](#catálogo-de-motores) |
| **Consultar norma y territorio** | Referencias a capítulos y numerales, datos oficiales del sitio y límites de cobertura. En agua y saneamiento, la referencia colombiana es el RAS adoptado mediante la **Resolución 0330 de 2017 y sus modificaciones aplicables**. [Datos disponibles](https://structai-api-235651108862.us-east1.run.app/data-status) · [RAS de Minvivienda](https://minvivienda.gov.co/reglamento-tecnico-del-sector-de-agua-potable-y-saneamiento-basico-ras/documento-compilatorio-resoluciones-330-de-2017-y-799-de-2021) |
| **Reproducir una investigación** | Hipótesis, protocolos y resultados que documentan qué se probó y con qué alcance. [Líneas de investigación](docs/LINEAS_DE_INVESTIGACION.md) · [Qué se mide y con qué límites](#qué-se-mide-y-con-qué-límites) |

## Cobertura por país

| País | Alcance documentado |
|---|---|
| **Colombia** | Base operativa. El catálogo detalla la normativa, los métodos y el estado de cada motor. |
| **Perú y Ecuador** | Investigación regional sobre fuentes nacionales y su posible uso en estudios de amenazas e hidrología. [Fuentes, avances y brechas](docs/F1_VERIFICACION_FUENTES_PERU_ECUADOR_2026-11.md) |

> Piloto en producción. StructAI apoya la evaluación de alternativas y la revisión técnica. La verificación y la firma del diseño corresponden al profesional responsable.

[Contrato de la API](docs/api/ENDPOINTS.md) · [Alcance y límites](#lo-que-todavía-no-es)

[![Versión](https://img.shields.io/github/v/release/wilmerjoseperezorozco-dev/structai?label=versi%C3%B3n&color=0ea5e9)](https://github.com/wilmerjoseperezorozco-dev/structai/releases)
[![CI](https://github.com/wilmerjoseperezorozco-dev/structai/actions/workflows/ci.yml/badge.svg)](https://github.com/wilmerjoseperezorozco-dev/structai/actions/workflows/ci.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.21851529.svg)](https://doi.org/10.5281/zenodo.21851529)

## Catálogo de motores

Tabla generada desde [`docs/motores.json`](docs/motores.json) y el código; el CI falla si se desactualiza. Cada motor tiene su ficha con endpoints, pruebas y límites conocidos.

<!-- catalogo-motores:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

| Motor | Normas y métodos | Endpoints | Contrato `ResultadoMotor` | Pruebas | Estado |
|---|---|---:|:---:|---:|---|
| [Acero formado en frío](packages/motor-acero-frio/README.md) | NSR-10 Título F.4 | 9 | sí | 72 | con endpoint |
| [Columnas multimaterial (compresión axial)](packages/motor-columnas/README.md) | NSR-10 F.2.5; NSR-10 F.2.9.2.2; NSR-10 G.4.3; NSR-10 G.12.9.2; NSR-10 C.10.10; NSR-10 B.2.3 y B.2.4 | 0 | no | 50 | sin endpoint |
| [Análisis estructural matricial](packages/motor-analisis/README.md) | NSR-10 Título A (FHE, derivas); NSR-10 Título B (combinaciones) | 2 | sí | 60 | con endpoint |
| [Análisis de precios unitarios](packages/motor-apu/README.md) | Catálogo Construdata 2026 (Barranquilla) | 5 | sí | 81 | con endpoint |
| [AquAI — acueducto y alcantarillado](packages/motor-aquai/README.md) | Resolución 0330 de 2017 (reemplazó al RAS 2000); Metodología tarifaria CRA | 19 | sí | 95 | con endpoint, despliegue verificado |
| [Concreto reforzado y excavación](packages/motor-concreto/README.md) | NSR-10 Título C; NSR-10 Título H | 8 | sí | 588 | con endpoint |
| [Deformación y pandeo](packages/motor-deformacion/README.md) | Mecánica de materiales (Euler-Bernoulli, Euler, Johnson) | 1 | sí | 58 | con endpoint |
| [Motor estructural (BIM)](packages/motor-estructural/README.md) | NSR-10 | 0 | sí | 32 | apagado en producción |
| [Exploración geotécnica](packages/motor-exploracion/README.md) | NSR-10 Título H.3 | 2 | sí | 27 | con endpoint |
| [GeoPot — laboratorio y sísmica](packages/motor-geopot/README.md) | NSR-10 Título A, Apéndice A-4 (zonificación por municipio); ACI 318; NTC 174; ASTM / INV E | 15 | sí | 109 | con endpoint |
| [Cimentaciones superficiales](packages/motor-geotecnia/README.md) | NSR-10 Título H.4 | 8 | sí | 111 | con endpoint, despliegue verificado |
| [Gerencia de obra](packages/motor-gerencia/README.md) | PMI, Practice Standard for Earned Value Management; Ley 51 de 1983 (festivos) | 11 | sí | 49 | con endpoint |
| [Protección contra incendios](packages/motor-incendios/README.md) | NSR-10 Títulos J y K; Parámetros NFPA (solo valores numéricos) | 0 | sí | 97 | sin endpoint |
| [Potencial de licuación](packages/motor-licuacion/README.md) | NSR-10 Título H; Procedimiento simplificado NCEER con SPT; LPI de Iwasaki | 2 | sí | 74 | con endpoint, despliegue verificado |
| [Cimentaciones profundas](packages/motor-pilotes/README.md) | NSR-10 Título H.4.4 y H.4.7; CCP-14 §10.7 | 3 | sí | 48 | con endpoint |
| [Redes hidráulicas](packages/motor-redes/README.md) | Resolución 0330 de 2017 | 4 | sí | 105 | con endpoint, despliegue verificado |
| [TopoVía — topografía vial](packages/motor-topovia/README.md) | Topografía clásica (poligonales, áreas medias, Brückner); MAGNA-SIRGAS / IGAC; INVIAS; AASHTO-93 | 4 | sí | 40 | con endpoint |
| [Diseño vial INVIAS](packages/motor-vias/README.md) | INVIAS 2008; AASHTO-93; NTC de materiales | 20 | sí | 76 | con endpoint |
| [Cargas de viento](packages/motor-viento/README.md) | NSR-10 Título B.6 | 2 | sí | 29 | con endpoint |
| [Vulnerabilidad de vivienda](packages/motor-vulnerabilidad-vivienda/README.md) | NSR-10 Título E; AIS (2004), manual de evaluación de vivienda | 3 | sí | 18 | con endpoint |
| [Priorización de vivienda](packages/motor-priorizacion/README.md) | Sin norma que fije el método (literatura de carteras de reforzamiento) | 2 | sí | 44 | con endpoint |
| [Escombros y plantas de trituración](packages/motor-escombros/README.md) | Res. 0472 de 2017 modificada por la Res. 1257 de 2021; Ley 1968 de 2019 (asbesto) | 2 | sí | 11 | con endpoint |
| [Avalúo de cargas](packages/motor-cargas/README.md) | NSR-10 Título B, capítulos B.2.4, B.3 y B.4 | 3 | sí | 22 | con endpoint |
| [Orquestador y diseño inverso](packages/orquestador/README.md) | NSR-10 (vía los motores que encadena) | 3 | sí | 232 | con endpoint |
| [Grafo del proyecto](packages/dag-proyecto/README.md) | No aplica (infraestructura de trazabilidad) | 2 | sí | 42 | con endpoint |

25 motores; 24 entregan el contrato uniforme. Los límites conocidos de cada uno están en su ficha y en [`docs/motores.json`](docs/motores.json).

<!-- catalogo-motores:fin -->

Cómo se conectan los motores entre sí (qué magnitud produce uno y consume otro): [`MATRIZ_COHERENCIA.md`](docs/MATRIZ_COHERENCIA.md). Qué está medido contra producción: [`REGISTRO_MOTORES.md`](docs/REGISTRO_MOTORES.md).

## Cómo está construido

```
Web (Next.js 15, PWA) ──► API (FastAPI en Cloud Run) ──► motores packages/motor-*  (cálculo determinístico)
                               │                    └──► contrato-motor            (ResultadoMotor, exigir)
                               ├──► consulta normativa: embeddings locales + Supabase pgvector + LLM (Groq)
                               └──► datos abiertos: SGC, IGAC, IDEAM, UNGRD, Apéndice A-4
```

| Capa | Qué usa |
|---|---|
| API | FastAPI · Pydantic 2 · slowapi (límite de tasa) · Supabase Auth (JWT) |
| Recuperación y síntesis | sentence-transformers (`paraphrase-multilingual-MiniLM-L12-v2`, local) · Groq · re-ranking |
| Cálculo | numpy · scipy · motores propios con el contrato `ResultadoMotor` |
| Reportes | reportlab (memorias en PDF) · openpyxl |
| Web | Next.js 15 · React 18 · TypeScript · Tailwind |
| Calidad | GitHub Actions: pruebas por motor, contrato OpenAPI con trinquete, catálogo, gitleaks · Sentry |
| Infraestructura | Google Cloud Run · Cloud Build · Vercel |

Licencias de las dependencias: [`LICENCIAS_DEPENDENCIAS.md`](docs/LICENCIAS_DEPENDENCIAS.md). Arquitectura completa, despliegue y secrets: [`DETALLE_TECNICO.md`](docs/DETALLE_TECNICO.md).

## Dónde encaja

Hay plataformas con IA para ingeniería estructural y normativa: asistentes que citan códigos (Eurocódigo, IBC/ASCE), calculadoras de elementos con fórmulas visibles y copilotos que extraen datos de planos. StructAI no compite en alcance con ellas. Su diferencia es el **contexto colombiano completo en un solo lugar**: NSR-10, Res. 0330, INVIAS y precios Construdata, y cada número viene con ecuación, supuestos y límites. Análisis comparativo y por qué no se afirma nada que no se pueda verificar de herramientas ajenas: [`docs/comparacion.md`](docs/comparacion.md).

## Qué se mide, y con qué límites

| Indicador (consulta normativa) | Resultado | Lectura honesta |
|---|---|---|
| Fidelidad / relevancia (RAGAS, n = 278) | 0,750 / 0,773 | Corrida con 28 % de fallos del juez por timeout; no permite afirmar mejoras ni caídas finas |
| Citas con soporte en el contexto | 88,2 % (239 de 271) | Verificación léxica, sin LLM |
| Proxy de alucinación numérica | 15,4 % (IC95 % 11,5–20,5) | Cota de cifras sin respaldo en el contexto, no una tasa de error |
| Recall@10 de recuperación | 0,69 (IC amplio) | Solapamiento léxico validado contra RAGAS (ρ = 0,59) |
| Latencia | mediana 3,8 s; p95 81 s (n = 53) | La cola larga existe y está documentada |

Métodos e intervalos: [`PROTOCOLO_METRICAS_SIN_LLM.md`](scripts/evaluacion/PROTOCOLO_METRICAS_SIN_LLM.md). Se publican también las métricas que salieron mal. Madurez por subsistema (TRL autoevaluado, sin revisión externa): [`MATRIZ_MADUREZ.md`](docs/MATRIZ_MADUREZ.md).

## Programa de investigación

Cada análisis se **preregistra antes de ejecutarse**, corrige por comparaciones múltiples y valida por departamento; los resultados nulos se publican igual que los positivos. Algunos resultados:

- **Susceptibilidad a movimientos en masa:** AUC 0,775 con pesos de evidencia; 0,830 al sumar cobertura y gradient boosting. En el Caribe el modelo completo no supera la pendiente sola (`research/protocolo-22`, `-24`).
- **Crecientes (IDEAM):** el ajuste estacionario por estación **no está calibrado** y el 44 % de las estaciones muestra tendencia; no se usa como base de diseño (`research/protocolo-21`).
- **Anomalías de caudal:** sumar la persistencia del mes anterior detecta mejor los saltos (AUC 0,854 → 0,901, se sostiene con bootstrap por departamento) (`research/anomalias-caudal`).

Tabla completa, tags reproducibles y bibliografía verificada: [`docs/investigacion/`](docs/investigacion/).

## Lo que todavía no es

- **Piloto, sin clientes ni cifras de uso.** No se publican números de usuarios porque no se miden en el repositorio.
- **No sustituye al ingeniero.** El puntaje de los motores sale siempre de código determinístico, nunca del modelo de lenguaje; cada resultado lleva el aviso de responsabilidad profesional.
- **Cobertura normativa parcial.** Los Títulos A y B de la NSR-10 tienen cierre verbatim parcial (A 45,6 %, B 41,9 % de los numerales auditados): [`fuentes-normativas.md`](docs/fuentes-normativas.md).
- **Ningún motor cumple aún las cuatro condiciones de «medido a producción»** ([`REGLAS_MOTORES_DE_CALCULO.md`](docs/REGLAS_MOTORES_DE_CALCULO.md)). El motor estructural/BIM está apagado en producción por memoria.
- **Validación externa acotada.** Falta la revisión técnica independiente de la extracción normativa por un ingeniero estructural externo.
- **Precios con fecha de carga, no de mercado.** El catálogo de APU es de Barranquilla; otras ciudades requieren ajuste.

## Desarrollo local

```bash
cd apps/web && npm install && npm run dev                                    # web
cd apps/api && pip install -r requirements.txt && uvicorn main:app --reload  # API
cd packages/motor-<nombre> && pip install -r requirements.txt && pytest tests/ -q   # un motor
python scripts/inventario/catalogo_motores.py --verificar                    # catálogo y fichas al día
python scripts/inventario/contrato_api.py --verificar                        # contrato de la API al día
```

Convenciones (secretos, contrato de la API, catálogo): [`CONTRIBUTING.md`](CONTRIBUTING.md). Reglas para agentes de programación: [`AGENTS.md`](AGENTS.md). Seguridad: [`SECURITY.md`](SECURITY.md).

## Versiones, cita y licencia

`commit` → `issue` → `milestone` por fase → `tag` y `release` por versión estable; `master` siempre estable. [Releases](https://github.com/wilmerjoseperezorozco-dev/structai/releases) · [`CHANGELOG.md`](CHANGELOG.md) · [política de versiones](docs/VERSIONES.md).

Se buscan alianzas con universidades, gremios y cámaras de comercio, sobre todo para la revisión técnica independiente: [`contacto-institucional.md`](docs/contacto-institucional.md). Acceso educativo gratuito para programas de ingeniería civil. Para citar, usa el DOI de arriba o [`CITATION.cff`](CITATION.cff).

Propiedad de Wilmer José Pérez Orozco, ver [`LICENSE`](LICENSE). Repositorio público con fines de demostración técnica, portafolio y colaboración académica; no es software de código abierto. *Construdata* es el nombre interno del repositorio.
