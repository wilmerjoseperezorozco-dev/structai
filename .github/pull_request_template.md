## Qué cambia y por qué

<!-- Una o dos frases. Enlace al issue: Closes #… -->
<!-- Reglas y pasos por tipo de cambio: docs/PROTOCOLO_CALIDAD.md (R1–R22) y docs/REGLAS_MOTORES_DE_CALCULO.md -->

## Si toca un motor de cálculo

- [ ] Pruebas rojo→verde contra una **referencia independiente** (analítica, publicada, tabla oficial o cálculo a mano escrito en el comentario), no contra la salida del código (R4)
- [ ] Si falta un dato que la norma pide: 422 que dice cuál; sin `"?"`, `-1` ni respaldo silencioso a otro método (R2)
- [ ] Campos de entrada con `ge/gt/le/lt` y `allow_inf_nan=False`; porcentajes con `le=100` (R3)
- [ ] Método numérico validado contra una solución exacta, publicada o de otro método, en la magnitud que decide y en los extremos del dominio (R21)
- [ ] Error de dominio → `ValueError` → 422, nunca 500; límite de tasa en el endpoint (R5)
- [ ] Fuera del dominio del modelo: `cumple = null` con advertencia, o `en_borde_dominio` (R11)
- [ ] Salida con `ResultadoMotor`; límites conocidos en `docs/motores.json`
- [ ] Revisión adversaria hecha o anotada como pendiente en `docs/registro_motores.json`

## Si toca normativa o datos

- [ ] La tabla vive en un solo módulo y cita fuente y vigencia (R1)
- [ ] Verifiqué la vigencia de la norma antes de ingestar (CLAUDE.md)
- [ ] Verifiqué con una consulta de retrieval real, no solo que el insert no falló

## Si cambia un endpoint o la web

- [ ] Actualicé a quien lo consume (formularios, textos, orquestador, MCP) en este mismo PR (R6)
- [ ] Informe o exportación: sale del modelo tipado y la prueba lee su contenido (R22)
- [ ] Página pública con canonical propio y en `sitemap.ts`, o `noindex` (R7)
- [ ] Variable de entorno nueva en su `.env.example`; si enciende algo visible, está en la lista §4 del protocolo (R8)

## Si cierra un issue («Closes #…»)

- [ ] Cada punto del alcance tiene aquí su endpoint y su prueba; lo que falta sigue abierto o tiene issue propio enlazado (R20)

## Siempre

- [ ] Pruebas locales pasan
- [ ] Sin secretos ni datos personales en el diff
- [ ] Dependencias nuevas declaradas en el paquete que las importa (R10)
- [ ] Regeneré los documentos generados que cambian, sin editarlos a mano (`registro_motores.py`, `matriz_madurez.py`, `licencias.py`, `contrato_api.py`, `catalogo_motores.py`) (R9)
