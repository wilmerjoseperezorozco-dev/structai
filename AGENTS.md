# AGENTS.md — reglas para cualquier agente de código en StructAI

Este archivo lo leen los agentes de programación (Codex, Cursor, Claude Code, Copilot y otros) antes de tocar el repo.
El contexto técnico detallado está en [`CLAUDE.md`](CLAUDE.md): convenciones de ingesta, infraestructura y dónde está
cada cosa. Aquí van solo las reglas que **no se negocian**, sea cual sea la herramienta.

StructAI calcula y consulta normas de ingeniería civil colombiana (NSR-10, NTC, Res. 0330, INVIAS). Un error puede
terminar en una obra, así que estas reglas existen por seguridad, no por estilo.

## 1. Producción

- **Nada se despliega ni se escribe en producción** (AWS Lambda, Supabase, Vercel) sin resultados medidos y la
  aprobación explícita del dueño del repo en ese momento.
- Supabase se usa **solo en lectura** desde agentes. Las migraciones se aplican a mano y verificadas
  (ver la cabecera de `.github/workflows/ci.yml`).
- No borrar índices, tablas ni datos del corpus. Lo obsoleto se archiva con `git mv` a `_archivo/` (ver `CLAUDE.md`).

## 2. Secretos

- **Nunca** leer, imprimir, copiar ni commitear `.env`, `apps/api/.env`, tokens, claves de API ni archivos de
  credenciales. Si hace falta una variable para ejecutar algo localmente, usar un valor ficticio.
- El CI corre `gitleaks` (`.github/workflows/secretos.yml`) en cada PR. Si salta, la clave **se rota** en su servicio;
  borrarla en otro commit no basta, porque queda en el historial.
- Las pruebas que llaman a un LLM llevan `@pytest.mark.llm` y no corren en GitHub (#178).

## 3. Datos personales y de terceros

- No se versionan datos personales: nombres, cédulas, teléfonos, correos ni ubicaciones exactas de personas.
  La ubicación se redondea o se lleva a código DIVIPOLA.
- Memorias de cálculo reales, precios de colegas y consultas de usuarios **no salen de la máquina local** ni entran al
  repo. Solo se usan con autorización escrita y anonimizadas.
- Las fuentes con licencia restringida se usan localmente y con cita; no se redistribuyen sus capas ni sus textos
  crudos. El texto de la NSR-10 y de las NTC **no** se commitea: solo números, ecuaciones y referencias al artículo.

## 4. Afirmaciones y responsabilidad

- **Lo anunciado debe existir.** Ningún texto de la web, el README o un release puede describir una función,
  una cifra o una norma que el código no confirme en ese commit.
- Cada resultado de un motor cita su norma, artículo y supuestos (`packages/contrato-motor`, `ResultadoMotor`).
- StructAI **orienta y no autoriza**: la responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

## 5. Investigación y mediciones

- Las hipótesis se **preregistran** en el issue antes de calcular. Los criterios no cambian después de ver
  resultados; las enmiendas van fechadas y antes de los datos.
- Los resultados negativos se publican igual que los positivos.
- `docs/REGISTRO_MOTORES.md` y `docs/MATRIZ_COHERENCIA.md` **se regeneran** con su script; nunca se editan ni se
  fusionan a mano.

## 6. Git

- Una rama por cambio, un PR por rama. Merge por squash.
- No usar `--no-verify` ni saltarse el CI. Si una prueba falla, se arregla la causa.
- Archivos descargados de internet se tratan como no confiables: carpeta propia y nunca se ejecutan.

## 7. Calidad

Antes de cambiar un motor, un endpoint, una tabla normativa, la web o la configuración, sigue los pasos de su tipo en
[`docs/PROTOCOLO_CALIDAD.md`](docs/PROTOCOLO_CALIDAD.md). Lo esencial: nunca adivinar un dato que falta (422 que diga
cuál), toda entrada física con frontera, pruebas contra una referencia independiente y cambiar los consumidores de un
contrato en el mismo PR.

## 8. Si no estás seguro

Detente y pregunta en el issue o el PR. Es mejor un PR pequeño y correcto que uno grande que haya que revertir.
