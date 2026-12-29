# bim-intelligence

Servidor MCP sobre modelos IFC, normas y proyectos locales, con Qdrant. Es experimental y no está conectado a la API.

## Carpetas de proyectos

El descubrimiento y la sincronización recorren las carpetas de `BIM_PROJECT_ROOTS`, separadas por `;` en Windows o `:` en Linux y macOS:

```
BIM_PROJECT_ROOTS=C:/proyectos;D:/obras
```

Sin la variable se usa solo `~/.claude/projects`. Si una carpeta configurada no existe, `listar_todos_proyectos` y
`sincronizar_ahora` lo avisan y siguen con las demás. Ponga la variable en su `.env` local, que no se versiona.

## Vigencia de las normas

`buscar_norma` devuelve en cada resultado `acto`, `anio` y `vigencia`. Un fragmento sin acto o año sale con vigencia «desconocida», y
uno del marco de la Resolución 1096 de 2000 sale como no vigente. El servidor nunca afirma que un texto esté vigente.

## Pruebas

```
python -m pytest -q packages/bim-intelligence/tests
```

Cubren la configuración de carpetas y las etiquetas de vigencia; no necesitan Qdrant ni IfcOpenShell.
