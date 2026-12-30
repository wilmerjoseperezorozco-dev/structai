# Cómo participar y convenciones de este repositorio

Documento vivo: refleja cómo se trabaja realmente en StructAI, no un ideal. Si algo aquí deja de ser cierto, se corrige aquí primero. Por encima de este documento están la [Constitución](CONSTITUCION.md) y el [Código de conducta](CODE_OF_CONDUCT.md).

## Cómo participar

### Formas de aportar (no todas requieren programar)

| Aporte | Para quién | Dónde |
|---|---|---|
| Reportar un error de norma, cálculo o precio | Cualquier persona que use StructAI | Plantillas de issue "Error normativo" y "Error de cálculo" |
| Aportar conocimiento de obra (rendimientos, desperdicios, errores frecuentes, prácticas regionales) | Ingenieros, residentes, maestros de obra | Plantilla "Dato de campo" |
| Proponer una pregunta de investigación | Estudiantes, docentes, semilleros | Plantilla "Propuesta de investigación (preregistro)" |
| Etiquetar o validar a ciegas | Ingenieros y estudiantes con criterio técnico | Tablero de validación (#532) |
| Revisión técnica independiente de un motor o de la extracción normativa | Ingenieros con experiencia en el área | [Colaboración institucional](docs/contacto-institucional.md) |
| Código, pruebas, documentación | Programadores | Pull request (pasos abajo) |

### Pasos para un pull request

1. **Busca o abre un issue antes de programar.** Si el cambio toca un cálculo o una medición, el issue lleva la referencia (norma, numeral o ejemplo publicado). Si es una hipótesis, lleva también su preregistro.
2. **Haz un fork y crea una rama desde `master`** con un nombre descriptivo (`fix/viga-cortante-c11`, `docs/guia-etiquetado`).
3. **Programa con las reglas de [`docs/PROTOCOLO_CALIDAD.md`](docs/PROTOCOLO_CALIDAD.md):**
   - pruebas contra una referencia independiente;
   - nunca adivinar un dato faltante;
   - toda entrada con frontera;
   - salida tipada.
4. **Corre las pruebas** del paquete que tocaste y los `--verificar` de los documentos generados (sección "Desarrollo local" del README).
5. **Abre el pull request** con la plantilla:
   - título convencional (`tipo(scope): descripción`, ≤ 120 caracteres);
   - `Closes #N` o `Refs #N`;
   - marca con honestidad las casillas que apliquen.
6. **Espera el CI y la revisión.** Solo el titular mergea, por squash.

### Términos de las contribuciones

Este repositorio **no es de código abierto**: su código es propiedad del titular ([`LICENSE`](LICENSE)). Para incorporar una contribución externa hacen falta términos escritos que cedan o licencien esa contribución. **El titular aún no ha definido esos términos.** Mientras tanto:

- los pull requests externos se reciben como **propuesta** y se discuten, pero **no se mergean**;
- los reportes, datos de campo y validaciones se agradecen y se citan en el issue. No se publican datos personales, salvo que la persona pida ser nombrada.

### Lo que nunca debe ir en un aporte

- Secretos, claves o archivos `.env`.
- Datos personales, presupuestos, planos o memorias de terceros sin autorización escrita.
- Texto de la NSR-10, de las NTC o de documentos con derechos de autor; solo números, ecuaciones y la referencia al numeral.
- Nombres de empresas o marcas en comparaciones o rankings.

# Convenciones técnicas

## Commits

Formato: `tipo(scope): descripción corta en imperativo`.

Tipos en uso: `feat`, `fix`, `refactor`, `docs`, `test`, `chore`.

**Scope** (recomendado para cambios de código, opcional para ingesta de contenido normativo):
- `web` — `apps/web`
- `api` — `apps/api`
- `apu`, `deform`, `aquai`, `geopot`, `vias`, `gerencia` — el motor correspondiente en `packages/motor-*`
- `infra` — `infra/`, CI/CD, configuración de deploy

Ejemplos reales de este repo:
```
fix(api): soportar HS256 legacy y ES256/JWKS en la verificación de JWT
feat(web): flujo de recuperación de contraseña
feat: cargar Titulo G real de NSR-10 (Estructuras de Madera y Guadua)
```

El último ejemplo (sin scope) es válido para commits de ingesta de contenido normativo que no pertenecen a un solo motor — no forzar un scope donde no hay uno claro.

## Paquetes Python (`packages/motor-*`)

Cada motor tiene su propio `pyproject.toml` (build backend `hatchling`) con las dependencias reales que importa su código — no una lista genérica copiada entre paquetes. Antes de agregar una dependencia nueva a un motor, verificar que efectivamente se importa en `src/`.

**El `pyproject.toml` es metadata de packaging, no un install editable funcional todavía**: los tests y el propio código de cada motor importan con `from src.X import Y` (no `from motor_apu.X import Y`), y hatchling no puede construir un wheel de `src/` sin config adicional (`[tool.hatch.build.targets.wheel]`) que además colisionaría entre motores si se instalan varios a la vez en el mismo entorno (todos declararían un paquete `src`). `pip install -e ".[dev]"` falla tal como está hoy — no lo intentes hasta que se agregue esa config.

Instalación real que funciona (deps directas, sin editable install):
```bash
cd packages/motor-<nombre>
pip install numpy scipy pydantic  # según lo que declare el pyproject.toml del motor
pytest tests/ --cov=src --cov-report=term-missing -v
```

## Cobertura real medida (`pytest --cov`, no estimada)

| Motor | Cobertura | Tests | Última medición |
|---|---|---|---|
| `motor-deformacion` | 93% | 40 pasan | 2026-07-19 |
| `motor-apu` | 75% | 6 pasan | 2026-07-19 |
| `motor-aquai` | 70% total (**91.5%** excluyendo `pdf_memoria.py`, sin tests propios) | 35 pasan | 2026-07-19 |
| `motor-geopot` | **82%** (`__init__.py` 100%) | 39 pasan | 2026-07-19 |
| `motor-vulnerabilidad-vivienda` | **99%** | 17 pasan | 2026-09-16 |
| `motor-vias` | **88%** | 46 pasan | 2026-07-20 |
| `motor-gerencia` | **96%** | 38 pasan | 2026-07-20 |
| `motor-estructural` | **86%** | 7 pasan | 2026-07-21 |
| `rag-audit-kit` | **98%** (líneas 57-58 de `cobertura.py` sin cubrir) | 19 pasan | 2026-09-16 |

`motor-aquai` pasó de 0% a 70% real (2026-07-19) escribiendo `tests/test_motor_aquai.py` — 35 tests que recalculan el valor esperado con la misma fórmula documentada en el módulo (o contra las tablas normativas de `ras2000_tablas.py`), no con números supuestos. `pdf_memoria.py` (generación de PDF, 0%) se dejó deliberadamente sin cubrir — no aporta valor de regresión de cálculo normativo. `rag_normativo.py` (búsqueda semántica sobre una tabla `normas_vigentes` que nunca se creó en Supabase, nunca conectado al flujo real) se eliminó por completo el 2026-08-02 junto con el endpoint `/aquai/normativa/buscar` que lo exponía — ver limpieza de código muerto de esa fecha.

`motor-geopot` pasó de 0% a 82% real (2026-07-19), mismo patrón, `tests/test_motor_geopot.py` — 39 tests cubriendo sismica.py, lab_suelos.py (USCS/AASHTO/Atterberg/Proctor/CBR/Granulometría), lab_concreto.py y lab_agregados.py, más un bloque final que ejercita directamente `src/__init__.py` (los wrappers que consume `apps/api/routers/geopot.py`), llevándolo a 100%. Dos hallazgos reales al correr los tests por primera vez (no se asumió nada): (1) un rango de plasticidad mal citado en el propio test (18% de IP es "Media plasticidad", no "Alta" — el código estaba bien, el test estaba mal); (2) el demo del propio módulo `lab_concreto.py` (`__main__`, cargas 260/268/255 kN sobre cilindros de 152mm) en realidad da fc≈14-15 MPa, muy por debajo del fc_diseño=21 MPa del mismo demo — no ilustra un caso "conforme" como parecía a primera vista. Se corrigieron ambos tests tras verificar el comportamiento real, no el código.

`motor-vias` pasó de 0% a 88% real (2026-07-20) — es el motor más grande (1814 líneas reales), con 7 verificadores NTC en `ntc_materiales_1.py` y 8 más en `ntc_materiales_2.py` (dos patrones de serialización distintos: dict plano vs. `dataclasses.asdict()`), además de diseño geométrico INVIAS, pavimentos AASHTO-93, mantenimiento y topografía. `tests/test_motor_vias.py`, 46 tests. Un hallazgo real documentado explícitamente en el test (no corregido, solo verificado tal como es): `mantenimiento.py::_determinar_prioridad` compara `prioridad.value < "alto"` como string, no por severidad — "bajo" < "alto" es `False` lexicográficamente, así que un TPD alto nunca sube una prioridad "bajo" directo a "alto", cae a "medio" en su lugar.

`motor-gerencia` pasó de 0% a 96% real (2026-07-20) — no tenía ni carpeta `tests/`. `tests/test_motor_gerencia.py`, 38 tests, todos pasaron en la primera corrida (sin hallazgos que corregir esta vez). Cubre EVM (`models.py::Snapshot`/`Project`, `evm.py`: clasificación de KPIs, score compuesto, tendencia, forecast EAC, resumen cruzado de portafolio) y ML predictivo (`ml_engine.py`: regresión lineal, detección de anomalías por z-score, fecha de término revisada, score de riesgo, forecast de KPIs, correlación de Pearson).

`motor-vulnerabilidad-vivienda` (2026-09-16, Fase 1 del issue #51) — motor nuevo, 99% de cobertura desde el primer commit. Encapsula el checklist ponderado real de 15 criterios de la AIS (Manual de Construcción, Evaluación y Rehabilitación Sismo Resistente de Viviendas de Mampostería, 2004, Capítulo II) — NO una adaptación de FEMA P-154 (ver la investigación de Fase 0 en el issue). Hallazgo real al escribir el test que reproduce el ejemplo resuelto del propio manual (pág. 2-23): el código inicial ponderaba el promedio CONTINUO de cada aspecto (ej. 2.67 para "estructurales") en vez de redondearlo primero al nivel entero más cercano (3) como hace el manual — daba 2.07 en vez de 2.1. El test contra el ejemplo real lo detectó antes de llegar a producción; corregido en `_redondear_a_nivel()`.

`motor-estructural` (InfraCortex) pasó de 0% a 86% real (2026-07-21) — el motor más reciente, BIM (IFC) → topología del nudo → chequeo determinista de cargas NSR-10 Títulos A/B/C. `tests/test_motor_estructural.py`, 7 tests, valores verificados contra una corrida end-to-end real vía `TestClient` de `/estructural/analizar-nudo` e `/estructural/inspeccion-estribos` antes de escribir las aserciones (no números supuestos). Un bug real encontrado y corregido antes de escribir los tests: `infracortex_core.py::extraer_topologia_nudo` calculaba la matriz de la columna pero nunca la asignaba (llamada sin guardar el resultado) — la función que por nombre extrae la topología del NUDO (viga + columna) en realidad descartaba la columna por completo, retornando solo 2 valores en vez de 3. Sin impacto en el veredicto NSR-10 actual (`chequeo_nsr10_nudo` solo usa propiedades escalares de la sección, no las matrices de rotación), pero sí en el campo `matriz_T12_columna_shape` de la respuesta y en cualquier feature futura que dependa de la rotación real de la columna. La PINN del prototipo quedó fuera de estas pruebas de julio; fue eliminada en agosto al confirmar que no se ejecutaba. También quedó fuera `generar_imagen_anotada` (dibujo/side-effect, sin valor de regresión).

**Actualización 2026-08-26**: `MultidisciplinaryPINN` se eliminó por completo (auditoría de higiene de ingeniería). No era solo "sin cubrir por estos tests" — se instanciaba en cada análisis real pero `.forward()`/`.loss_function()` nunca se llamaban desde ningún camino de código; el veredicto siempre salió 100% de `load_engine.py` (fórmulas clásicas, sin red neuronal). Los 7 tests de arriba siguen pasando sin cambios (nunca la importaban). Pipeline real hoy: BIM (IFC) → topología del nudo → chequeo NSR-10 A/B/C, sin PINN.

**Con los 7 motores medidos, el piso real hoy es 70% (motor-aquai) y el techo 96% (motor-gerencia)** — se fija **75% como target mínimo por motor** (por debajo del promedio real, con margen para que futuros motores nuevos no bloqueen CI mientras se estabilizan). `motor-aquai` queda como el único bajo ese target — subirlo pasa por escribir tests para `pdf_memoria.py` o aceptar que ese archivo se excluya explícitamente de la medición de cobertura (`--cov-report` con `omit`), no por inventar tests triviales solo para subir el número.

`rag-audit-kit` (agregado 2026-09-16, idea 1 del roadmap) no es un motor de dominio — es una herramienta de auditoría del propio corpus RAG, domain-agnostic. Se mide y lista acá por el mismo criterio de "cobertura real, no estimada", pero queda fuera del target de 75%/motor de arriba (ya lo supera con margen, 98%).

## Qué NO se ha estandarizado todavía (a propósito)

- **Formato de respuesta de API** (`{ data, error?, metadata? }`): no está aplicado todavía en los routers de `apps/api` — cambiarlo requiere tocar `apps/web` en el mismo commit porque los clientes ya parsean la forma actual de cada endpoint. Pendiente, no urgente.

## Versionado de rutas (`/v1/`)

Actualizado 2026-08-02 — ya no es cierto que las rutas no estén versionadas.

Cada endpoint de `apps/api` está registrado dos veces: en su ruta original sin prefijo (la que usa `apps/web` hoy) y en `/v1/<misma-ruta>`. Apilar un segundo decorador `@app.X("/v1/...")` sobre la misma función, o incluir el mismo `APIRouter` una segunda vez con `prefix="/v1"` — ninguna de las dos rutas cambia de comportamiento, es puro alias aditivo.

Por qué: cuando en algún momento haya que romper un contrato de un endpoint, los clientes nuevos pueden moverse a `/v1` (o a un futuro `/v2`) mientras la ruta sin prefijo sigue sirviendo a quien no haya migrado — sin necesitar coordinar un deploy simultáneo de frontend y backend para cada cambio incompatible.

## Flujo de staging

`apps/web` en Vercel: cualquier rama que no sea `master` genera un Preview Deployment automático al abrir un Pull Request (URL propia, aislada de producción, comentada directo en el PR por el bot de Vercel).

Para un cambio grande/riesgoso en el frontend:
1. Trabajar en una rama (`staging` u otra) en vez de directo en `master`.
2. Abrir un PR hacia `master` — el preview aparece solo, sin config adicional.
3. Revisar el preview, y recién ahí mergear.

`apps/api` en AWS Lambda (desde el 2026-12-09; antes Cloud Run y DigitalOcean) no tiene previews ni staging. Se despliega a mano desde GitHub: **Actions → Desplegar → Run workflow** sobre `master`. El workflow (`.github/workflows/desplegar.yml`) exige el CI de ese commit en verde y la aprobación del responsable, y entra a AWS por OIDC, sin claves guardadas. Un push a `master` no despliega la API; la web sí se publica sola en Vercel. El procedimiento completo, la reversión y el respaldo desde la PC están en `infra/aws/README.md`, que es la única guía: aquí no se repiten los pasos. Un ambiente de staging real de backend requeriría una segunda función de Lambda y, para no arriesgar datos de producción, un segundo proyecto de Supabase — evaluado, no implementado por costo/complejidad frente al beneficio en esta etapa del piloto.

## Secretos

El CI corre `gitleaks` en cada PR y en cada push a `master` (`.github/workflows/secretos.yml`, reglas en `.gitleaks.toml`). Si marca una línea:

1. **Rota la clave** en su servicio (Groq, Supabase, Google Cloud, etc.). Borrarla en otro commit no basta: sigue en el historial.
2. Si es un falso positivo (un ejemplo o un valor ficticio), agrégalo a `.gitleaks.toml` con un comentario que explique por qué.

El historial completo se revisa a mano desde Actions → Secretos → *Run workflow* con "historial" activado. Las reglas para agentes de código están en [`AGENTS.md`](AGENTS.md).

## Contrato de la API

`docs/api/openapi.json` y `docs/api/ENDPOINTS.md` se **generan** desde el código con `python scripts/inventario/contrato_api.py` (#356); no se editan a mano. Si cambias un router, el job de la API en el CI falla hasta que el contrato se regenere. Como el resultado depende de las versiones exactas de FastAPI y Pydantic, el CI deja el contrato regenerado como artefacto `contrato-api` en la corrida fallida: descárgalo, revisa el diff y commitéalo. Todo endpoint nuevo lleva `response_model`: el número de endpoints sin esquema de salida solo puede bajar.

## Catálogo y README de cada motor

La ficha de cada motor (el bloque entre las marcas `ficha-catalogo` de `packages/<motor>/README.md`) se **genera** con `python scripts/inventario/catalogo_motores.py` (#357). A mano solo se edita `docs/motores.json`: qué calcula, normas, rutas y límites conocidos, cada límite con su issue o archivo de origen. Endpoints, pruebas, contrato, CI y despliegue los calcula el script desde el código. Un motor nuevo en `packages/` sin entrada en el catálogo hace fallar el CI. Lo que escribas fuera de las marcas del README se conserva.

## Protocolo de calidad

Las reglas R1–R11 y los pasos por tipo de cambio (motor, tabla normativa, endpoint, página web, variable de entorno, dependencia, merge) están en [`docs/PROTOCOLO_CALIDAD.md`](docs/PROTOCOLO_CALIDAD.md). Cuatro chequeos las hacen cumplir en el CI: `apps/api/tests/test_robustez_entradas.py` (ningún 500, cuelgue ni centinela con entradas degeneradas en todos los endpoints de cálculo, y el trinquete de campos sin frontera), `scripts/inventario/variables_entorno.py --verificar`, `scripts/inventario/seo_web.py --verificar` y los `--verificar` de los archivos generados.
