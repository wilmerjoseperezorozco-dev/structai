# motor-priorizacion

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Priorización de vivienda

Qué viviendas intervenir primero y con qué intervención cuando el presupuesto no alcanza: mochila entera con opciones excluyentes y obras que cubren todo un grupo (p. ej. estabilizar una ladera, #394), la opción demoler y reconstruir con el costo del escombro declarado (#390), equidad por zona, curva de presupuesto y sensibilidad.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | Sin norma que fije el método (literatura de carteras de reforzamiento) |
| Endpoints | 2 (2 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 44 funciones en 4 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| GET | `/priorizacion/salud` | — | SaludPriorizacion | Salud |
| POST | `/priorizacion/vivienda` | PriorizacionRequest | PriorizacionResponse | Qué viviendas intervenir primero y con qué intervención, dado un presupuesto |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- El índice de riesgo por vivienda lo declara el usuario. La calculadora de fragilidad (riesgo.py) está verificada solo analíticamente: ningún caso colombiano publicado fue reproducible (#379).
- Dice cuántas viviendas de cada grupo intervenir, no cuáles; no asigna subsidios ni declara una vivienda segura (#378).
- El factor de riesgo de una obra de grupo lo declara el usuario; el motor no estima cuánto reduce una estabilización (#394).

### Cómo correr las pruebas

```bash
cd packages/motor-priorizacion
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->

Decide **qué viviendas intervenir primero y con qué intervención** cuando el presupuesto no alcanza para todas. Es la fase V1 de la rama de vivienda (#376, #378). Diseño: [`docs/investigacion/VIVIENDA_PRIORIZACION_2026-11.md`](../../docs/investigacion/VIVIENDA_PRIORIZACION_2026-11.md).

> Orienta la priorización técnica; no asigna subsidios ni reemplaza la inspección ni el estudio de cada vivienda. Ningún resultado indica que una vivienda quede segura o habitable.

## Qué entra

Una cartera **agregada** de grupos de viviendas parecidas. Ningún dato de personas ni direcciones.

| Campo | Qué es |
|---|---|
| `zona` | Barrio o manzana. Se usa para la equidad. |
| `viviendas` | Cuántas viviendas tiene el grupo |
| `ocupantes_por_vivienda` | Por defecto 1 |
| `riesgo_base` | Índice de riesgo por vivienda entre 0 y 1. **Lo define quien usa el motor**: probabilidad anual de daño grave, o vulnerabilidad normalizada multiplicada por la amenaza. |
| `opciones` | Cada una con `costo_por_vivienda` (COP, desde los APU) y `riesgo_residual` después de intervenir |

Además entran el `presupuesto` y, opcionalmente, `reduccion_minima_por_zona`: la fracción del riesgo de **cada** zona que debe bajar.

## Qué calcula

```text
máx   Σ x[g,o] · ocup_g · (r_g − r_go)
s.a.  Σ x[g,o] · costo_go ≤ B
      Σ_o x[g,o] ≤ n_g                                  (cada vivienda recibe a lo sumo una opción)
      reducción de la zona z ≥ α · riesgo de la zona z   (equidad, opcional)
      x entero
```

Lo resuelve `scipy.optimize.milp` (HiGHS, licencia MIT) con brecha 0, así que el resultado es el óptimo exacto mientras el modelo cabe en el límite de variables (ver «Obras de grupo»); por encima, la salida trae la brecha certificada. La salida trae:

- las asignaciones, ordenadas por riesgo reducido por millón de pesos;
- el resumen por zona;
- la curva de presupuesto contra riesgo reducido;
- dos escenarios de sensibilidad: las intervenciones elegidas rinden 20 % menos, y los costos suben 20 %.

Si la asignación cambia más del 20 % en un escenario, se marca `en_borde_dominio` y se advierte.

### Obras de grupo (#394)

Cada grupo puede declarar hasta 5 `obras_grupo` (`nombre`, `costo_total`, `factor_riesgo`). Una obra de este tipo, como la estabilización de una ladera o un drenaje, cubre a **todas** las viviendas del grupo. Multiplica el riesgo que queda en cada vivienda por `factor_riesgo`, y sus efectos se combinan de forma multiplicativa con los de las intervenciones por vivienda. Se elige como máximo una obra por grupo.

La formulación está desagregada: x[g,o,k] cuenta las viviendas con la opción o bajo la rama k (k = 0 significa sin obra) e y[g,k] indica qué obra se hace. El beneficio queda lineal y la relajación es ajustada. Los efectos se reparten así:

- la obra recibe la reducción que produce sobre todas las viviendas del grupo;
- cada intervención recibe solo lo que agrega encima de la obra.

Tiempo de respuesta acotado:

- Con más de `MAX_VARIABLES_EXACTO` = 1500 variables, se usa directamente la heurística de redondeo del LP. Su brecha respecto a la cota del LP queda certificada en la salida.
- Si el óptimo base tarda más de 1,5 s, la curva y la sensibilidad se calculan con la heurística, y la salida lo advierte.

### Demoler y reconstruir (#390)

Una opción con `tipo: "demoler_reconstruir"` compite con las de reforzar dentro del mismo grupo. Su costo es `costo_por_vivienda + costo_escombro_por_vivienda`; el escombro incluye demolición, cargue, transporte, disposición y asbesto. El motor **no estima el escombro**: lo declara el usuario.

Hay dos advertencias:
- **La opción no declara `costo_escombro_por_vivienda`.** Si el costo ya está en `costo_por_vivienda`, se declara 0 y no se advierte.
- **Demoler gana en todos los grupos donde compite con reforzar.** Puede indicar que falta el escombro o que el riesgo después de reconstruir está subestimado. Una tarjeta roja ATC-20 significa «no ocupar», no «demoler».

Ejemplo (prueba `tests/test_demoler_390.py`): un grupo de 10 viviendas con 4 ocupantes, riesgo 0,6 y 180 M COP de presupuesto.
- Opciones: reforzar cuesta 30 M y deja riesgo 0,15; demoler y reconstruir cuesta 36 M y deja 0,02.
- Sin escombro gana demoler: 5 viviendas, 11,6 ocupantes-riesgo.
- Con un escombro de 8 M por vivienda gana reforzar: 6 viviendas, 10,8 ocupantes-riesgo.
- Los 8 M salen de ~55 m² por el rango de demolición convencional más transporte del E0: 67.000–161.000 COP/m². Ver `docs/investigacion/ESCOMBROS_E0_DATOS_2026-11.md`. Ese rango no incluye disposición, alto riesgo ni asbesto, que siguen sin dato en #397.

## Cómo se verifica

Las pruebas comparan el óptimo con la **enumeración exhaustiva** de todas las asignaciones posibles en carteras pequeñas. Esa comparación es el criterio de cierre del #378. También hay casos derivados a mano.

## Límites

- **El motor no calcula el riesgo: lo optimiza.** Si el índice está mal, el orden está mal. La fase V2 (#379) contrasta el método con un caso publicado.
- **No dice cuáles viviendas, solo cuántas** de cada grupo.
- **El factor de una obra de grupo lo declara el usuario.** El motor no estima cuánto reduce el riesgo una estabilización; ese número debe venir de un estudio de la ladera.
- **La tipología puede no explicar el daño.** En Medellín, el daño no lo explicaba el tipo de construcción (ver la V0, `docs/investigacion/V0_REVISION_NOVEDAD_VIVIENDA.md`). Un índice basado solo en tipología puede equivocarse.

## Calculadora de riesgo (V2, #379)

`src/riesgo.py` calcula un índice de riesgo para alimentar `riesgo_base` y `riesgo_residual` a partir de la fragilidad de cada tipología:

- fragilidad lognormal por estado de daño: P(DS ≥ i | IM) = Φ(ln(IM/mediana)/β);
- razón de pérdida esperada: Σ P(DS = i) · razón_i;
- pérdida anual esperada sobre una curva de amenaza, por trapecio. La cola por encima de la mayor intensidad es una cota inferior.

Las curvas que se cruzan o las entradas inválidas devuelven un error; no se recortan en silencio. Las pruebas usan valores derivados a mano.

**Verificada solo analíticamente.** Ningún caso colombiano fue reproducible con lo publicado bajo una licencia admisible: Sabana Centro (2023) y Manizales (2017) publican las entradas solo en figuras, y Barrancabermeja (2018) y Bogotá (2013) no tienen licencia CC BY. Detalle en #379.
