# Política de versiones, tags y trazabilidad

Objetivo: que cualquier estado importante del proyecto sea **identificable, reproducible y citable**, y que cada cambio se pueda seguir desde el commit hasta la versión que lo publicó.

```
commit pequeño  →  issue (qué y por qué)  →  milestone (fase)  →  tag / release (estado estable)
```

## Ramas

`master` es siempre la versión estable: compila, pasa la CI y es lo que alimenta producción. El trabajo largo se hace en ramas cortas (`feat/…`, `fix/…`) y entra por pull request. No se etiqueta nada sobre un árbol con cambios sin revisar.

## Versionado semántico (`vX.Y.Z`)

| Cambio | Incrementa | Ejemplo |
|---|---|---|
| Funcionalidad nueva compatible (motor, corpus, endpoint, análisis publicado) | `Y` | `v1.16.0` |
| Corrección sin cambiar el comportamiento esperado | `Z` | `v1.16.1` |
| Cambio incompatible de API pública, esquema de base de datos o comportamiento | `X` | `v2.0.0` |

`v2.0.0` se reserva para una ruptura real, no para un hito de marketing.

**Los tags de versión son planos** (`v1.15.0`). El nombre descriptivo va en el título del release (`v1.15.0 — Programa de investigación del Caribe…`). Los releases `v1.1.0`–`v1.9.0` se crearon con un sufijo en el tag; como SemVer interpreta un sufijo como pre-release (y lo ordena *antes* de la versión plana), existe además un tag plano en el mismo commit. Ambos se conservan para no romper enlaces.

## Tags de investigación (`research/…`)

Marcan un **estado cerrado y reproducible** de una línea de investigación: el commit donde ya están el protocolo, el código y los resultados. Se usan solo para eso.

| Tag | Qué fija |
|---|---|
| `research/protocolo-NN` | Resultados del protocolo NN (o, si se indica, el estado preregistrado antes de ejecutar) |
| `research/hN` | Resultados de una hipótesis concreta |
| `research/<tema>` | Una línea cerrada que no corresponde a un protocolo numerado (por ejemplo `precios-p1-p3`) |

Regla: un protocolo se **preregistra antes de ejecutar** y el tag va en el commit de resultados. Si hay estado preregistrado que importa conservar (como el protocolo 23), tiene su propio tag y la descripción lo dice. Los resultados nulos o negativos se etiquetan igual que los positivos.

## Milestones

Un milestone agrupa los issues de una fase y suele coincidir con un release. Los issues de visión (“no construir sin pedido”) viven en `Backlog: visión` para no mezclarse con el trabajo activo. Un milestone se cierra cuando se publica su release.

## Títulos de PR y versión sugerida

Los PR entran con squash, así que **el título del PR es el commit de `master`**. Debe ser un commit convencional: `tipo(alcance): descripción`, con `!` antes de los dos puntos si rompe algo (`feat(api)!: …`). Tipos válidos: `feat`, `fix`, `perf`, `refactor`, `revert`, `research`, `eval`, `datos`, `docs`, `test`, `chore`, `ci`, `build`, `deps`, `style`. El workflow `titulo-pr.yml` lo verifica en cada PR (`scripts/mantenimiento/titulo_pr.py`).

Con eso, `changelog.py --siguiente` sugiere la versión: un `!` o «BREAKING CHANGE» sube `X`, un `feat` sube `Y`, lo demás sube `Z`. Es una sugerencia; la regla de la tabla de arriba manda y una persona decide.

## Fuente única de versión

`API_VERSION` en `apps/api/main.py` es la versión; `CITATION.cff` se escribe desde ella con `changelog.py --fijar-version X.Y.Z [--fecha AAAA-MM-DD]`, y `--verificar-release` falla si no coinciden. Los `package.json` de los workspaces no se versionan con el monorepo: la versión pública es el tag.

## Cómo publicar una versión

1. `master` limpio y la CI en verde.
2. `python scripts/mantenimiento/changelog.py --borrador` imprime los commits desde el último tag, agrupados por tipo, y `--siguiente` sugiere el número. Úselos de apoyo: mover lo de `[Sin publicar]` en [`CHANGELOG.md`](../CHANGELOG.md) a la nueva versión, con fecha y periodo, redactado a mano.
3. `python scripts/mantenimiento/changelog.py --fijar-version X.Y.Z` (escribe `API_VERSION` y `CITATION.cff`).
4. Comprobar en local: `python scripts/mantenimiento/changelog.py --verificar-release vX.Y.Z` (tag, sección del CHANGELOG, `API_VERSION` y `CITATION.cff` deben coincidir).
5. Tag anotado: `git tag -a vX.Y.Z -m "…"` y `git push origin vX.Y.Z`.
6. El workflow `release.yml` comprueba que el commit del tag esté en `master` y que su CI haya terminado en verde (`commit_release.py`; si falta, falló, sigue corriendo o no se puede consultar, no crea nada), repite la verificación y crea el release en **borrador** con las notas del CHANGELOG. Revisarlo en GitHub y publicarlo a mano; no se publica solo.
7. Cerrar el milestone de la fase y abrir el siguiente.

## Mantenimiento mensual

El día 1 de cada mes, `mantenimiento-mensual.yml` verifica sobre `master` que los archivos generados sigan al día (registro, matriz, catálogo de motores y de la web, historial de la web, variables de entorno, SEO), publica las cifras públicas en el resumen de la ejecución (`scripts/inventario/metricas_publicas.py`: motores, contrato, pruebas, endpoints tipados, última versión) y, si algo quedó desactualizado o la última versión tiene más de 45 días con commits sin publicar, abre o comenta el issue «Mantenimiento mensual: …». Solo avisa; no cambia el repositorio.

## Cómo citar

Para citar un resultado, usa el tag `research/…` correspondiente o la versión; el DOI de Zenodo de la portada identifica el proyecto. Todas las cifras públicas indican fecha y cómo reproducirlas.
