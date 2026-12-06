# StructAI — IA con trazabilidad normativa para ingeniería civil en Colombia

[![Web](https://img.shields.io/badge/web-structai.online-0ea5e9)](https://www.structai.online)
[![Versión](https://img.shields.io/github/v/release/wilmerjoseperezorozco-dev/structai?label=versi%C3%B3n&color=0ea5e9)](https://github.com/wilmerjoseperezorozco-dev/structai/releases)
[![CI](https://github.com/wilmerjoseperezorozco-dev/structai/actions/workflows/ci.yml/badge.svg)](https://github.com/wilmerjoseperezorozco-dev/structai/actions/workflows/ci.yml)
[![Secretos](https://github.com/wilmerjoseperezorozco-dev/structai/actions/workflows/secretos.yml/badge.svg)](https://github.com/wilmerjoseperezorozco-dev/structai/actions/workflows/secretos.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.21851529.svg)](https://doi.org/10.5281/zenodo.21851529)
[![Estado en vivo](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fstructai-api-235651108862.us-east1.run.app%2Fdata-status&query=%24.corpus_normativo.nsr10_chunks.chunks&label=chunks%20NSR-10%20en%20vivo&color=16a34a)](https://structai-api-235651108862.us-east1.run.app/data-status)

**StructAI** responde preguntas de ingeniería civil citando la norma colombiana exacta (NSR-10, Res. 0330 de 2017, NTC, INVIAS) con capítulo y numeral. Calcula con motores determinísticos que declaran ecuación, unidades, supuestos y límites, y consulta datos oficiales abiertos del sitio de la obra. Si la información no está cargada, lo dice en lugar de inventarla.

**[Probar en structai.online](https://www.structai.online)** · [Catálogo de motores](#catálogo-de-motores) · [Contrato de la API](docs/api/ENDPOINTS.md) · [Qué se mide](#qué-se-mide-y-con-qué-límites) · [Lo que todavía no es](#lo-que-todavía-no-es)

> Piloto en producción, sin clientes todavía. Plan gratuito con la NSR-10 completa. Resultado de apoyo al diseño: orienta y no autoriza; la responsabilidad es del ingeniero (Ley 400 de 1997).

## Qué hace, en tres líneas

| | Qué recibe el ingeniero | Cómo se comprueba |
|---|---|---|
| **Consulta normativa** | El requisito exacto de la NSR-10 (títulos A–K), NTC y SG-SST, con cita verificable; abstención cuando no hay base | Cada respuesta cita título y numeral |
| **Cálculo** | 21 motores (estructuras, geotecnia, agua, vías, viento, APU, gerencia, topografía…) con salida uniforme | [Catálogo](#catálogo-de-motores) y [`docs/api/ENDPOINTS.md`](docs/api/ENDPOINTS.md) |
| **Datos del sitio** | Amenaza sísmica por municipio (Apéndice A-4 y SGC), suelos IGAC, caudales IDEAM, emergencias UNGRD, susceptibilidad a movimientos en masa | [`/data-status`](https://structai-api-235651108862.us-east1.run.app/data-status) |

## Así se ve un resultado

Todo motor con contrato entrega cada resultado con la misma forma (`ResultadoMotor`). Ejemplo real de `POST /viento/presiones-componentes`, para una cubierta en zona 3 con V = 28 m/s:

```json
{
  "valor": { "succion_neta_pa": -954.5, "gcp_succion": -2.419, "gcpi": 0.18,
             "presion_neta_pa": 227.6, "gcp_presion": 0.44 },
  "unidad_si": "Pa",
  "ecuacion": "p = qh·(GCp − (±GCpi)) (NSR-10 B.6.5.12, componentes y revestimientos)",
  "referencia_normativa": "NSR-10 B.6.5 (Método 2); validado contra FEMA P-55, Ejemplo 8.7 (#292); GCp de la Fig. B.6.5-8C",
  "supuestos": ["V = 28 m/s (dato del ingeniero)", "exposición C; Kz = 0.899 en h = 6 m (Tabla B.6.5-3, caso 1)", "…"],
  "en_borde_dominio": false,
  "advertencias": [],
  "aviso_responsabilidad_profesional": "Resultado de apoyo al diseño: no sustituye el criterio, la verificación ni la firma…"
}
```

Si falta un dato o está fuera del alcance, la API responde **422 citando la norma**: no asume valores por defecto ([`REGLAS_MOTORES_DE_CALCULO.md`](docs/REGLAS_MOTORES_DE_CALCULO.md)).

Para probarla tú mismo, [`examples/`](examples/README.md) tiene casos listos para mandar a la API, cada uno con su referencia publicada o calculada a mano, y un script que compara la respuesta con lo esperado. La documentación interactiva de los endpoints está en [`/docs`](https://structai-api-235651108862.us-east1.run.app/docs).

## Catálogo de motores

Tabla generada desde [`docs/motores.json`](docs/motores.json) y el código; el CI falla si se desactualiza. Cada motor tiene su ficha con endpoints, pruebas y límites conocidos.

<!-- catalogo-motores:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

| Motor | Normas y métodos | Endpoints | Contrato `ResultadoMotor` | Pruebas | Estado |
|---|---|---:|:---:|---:|---|
| [Acero formado en frío](packages/motor-acero-frio/README.md) | NSR-10 Título F.4 | 9 | sí | 72 | con endpoint |
| [Columnas multimaterial (compresión axial)](packages/motor-columnas/README.md) | NSR-10 F.2.5; NSR-10 F.2.9.2.2; NSR-10 G.4.3; NSR-10 G.12.9.2; NSR-10 C.10.10; NSR-10 B.2.3 y B.2.4 | 0 | no | 35 | sin endpoint |
| [Análisis estructural matricial](packages/motor-analisis/README.md) | NSR-10 Título A (FHE, derivas); NSR-10 Título B (combinaciones) | 2 | sí | 57 | con endpoint |
| [Análisis de precios unitarios](packages/motor-apu/README.md) | Catálogo Construdata 2026 (Barranquilla) | 5 | sí | 65 | con endpoint |
| [AquAI — acueducto y alcantarillado](packages/motor-aquai/README.md) | Resolución 0330 de 2017 (reemplazó al RAS 2000); Metodología tarifaria CRA | 18 | sí | 89 | con endpoint, despliegue verificado |
| [Concreto reforzado y excavación](packages/motor-concreto/README.md) | NSR-10 Título C; NSR-10 Título H | 8 | sí | 476 | con endpoint |
| [Deformación y pandeo](packages/motor-deformacion/README.md) | Mecánica de materiales (Euler-Bernoulli, Euler, Johnson) | 1 | sí | 58 | con endpoint |
| [Motor estructural (BIM)](packages/motor-estructural/README.md) | NSR-10 | 0 | sí | 29 | apagado en producción |
| [Exploración geotécnica](packages/motor-exploracion/README.md) | NSR-10 Título H.3 | 2 | sí | 27 | con endpoint |
| [GeoPot — laboratorio y sísmica](packages/motor-geopot/README.md) | NSR-10 Título A, Apéndice A-4 (zonificación por municipio); ACI 318; NTC 174; ASTM / INV E | 15 | sí | 109 | con endpoint |
| [Cimentaciones superficiales](packages/motor-geotecnia/README.md) | NSR-10 Título H.4 | 8 | sí | 109 | con endpoint, despliegue verificado |
| [Gerencia de obra](packages/motor-gerencia/README.md) | PMI, Practice Standard for Earned Value Management; Ley 51 de 1983 (festivos) | 11 | sí | 49 | con endpoint |
| [Protección contra incendios](packages/motor-incendios/README.md) | NSR-10 Títulos J y K; Parámetros NFPA (solo valores numéricos) | 0 | sí | 97 | sin endpoint |
| [Potencial de licuación](packages/motor-licuacion/README.md) | NSR-10 Título H; Procedimiento simplificado NCEER con SPT; LPI de Iwasaki | 2 | sí | 67 | con endpoint, despliegue verificado |
| [Cimentaciones profundas](packages/motor-pilotes/README.md) | NSR-10 Título H.4.4 y H.4.7; CCP-14 §10.7 | 3 | sí | 46 | con endpoint |
| [Redes hidráulicas](packages/motor-redes/README.md) | Resolución 0330 de 2017 | 4 | sí | 105 | con endpoint, despliegue verificado |
| [TopoVía — topografía vial](packages/motor-topovia/README.md) | Topografía clásica (poligonales, áreas medias, Brückner); MAGNA-SIRGAS / IGAC; INVIAS; AASHTO-93 | 4 | sí | 40 | con endpoint |
| [Diseño vial INVIAS](packages/motor-vias/README.md) | INVIAS 2008; AASHTO-93; NTC de materiales | 20 | sí | 76 | con endpoint |
| [Cargas de viento](packages/motor-viento/README.md) | NSR-10 Título B.6 | 2 | sí | 25 | con endpoint |
| [Vulnerabilidad de vivienda](packages/motor-vulnerabilidad-vivienda/README.md) | NSR-10 Título E; AIS (2004), manual de evaluación de vivienda | 3 | sí | 18 | con endpoint |
| [Priorización de vivienda](packages/motor-priorizacion/README.md) | Sin norma que fije el método (literatura de carteras de reforzamiento) | 2 | sí | 44 | con endpoint |
| [Escombros y plantas de trituración](packages/motor-escombros/README.md) | Res. 0472 de 2017 modificada por la Res. 1257 de 2021; Ley 1968 de 2019 (asbesto) | 2 | sí | 11 | con endpoint |
| [Avalúo de cargas](packages/motor-cargas/README.md) | NSR-10 Título B, capítulos B.2.4, B.3 y B.4 | 3 | sí | 22 | con endpoint |
| [Orquestador y diseño inverso](packages/orquestador/README.md) | NSR-10 (vía los motores que encadena) | 3 | sí | 196 | con endpoint |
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

Principios, responsabilidades y datos: [`CONSTITUCION.md`](CONSTITUCION.md). Cómo participar y convenciones: [`CONTRIBUTING.md`](CONTRIBUTING.md). Conducta de la comunidad: [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md). Reglas para agentes de IA: [`AGENTS.md`](AGENTS.md). Seguridad: [`SECURITY.md`](SECURITY.md).

## Versiones, cita y licencia

`commit` → `issue` → `milestone` por fase → `tag` y `release` por versión estable; `master` siempre estable. [Releases](https://github.com/wilmerjoseperezorozco-dev/structai/releases) · [`CHANGELOG.md`](CHANGELOG.md) · [política de versiones](docs/VERSIONES.md).

Se buscan alianzas con universidades, gremios y cámaras de comercio, sobre todo para la revisión técnica independiente: [`contacto-institucional.md`](docs/contacto-institucional.md). Acceso educativo gratuito para programas de ingeniería civil. Para citar, usa el DOI de arriba o [`CITATION.cff`](CITATION.cff).

Propiedad de Wilmer José Pérez Orozco, ver [`LICENSE`](LICENSE). Repositorio público con fines de demostración técnica, portafolio y colaboración académica; no es software de código abierto. *Construdata* es el nombre interno del repositorio.
