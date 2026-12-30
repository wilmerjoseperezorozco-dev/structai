# Preregistro: ¿ayuda conocer de antemano la confiabilidad de una variable? Prueba en Chile (2026-12-29)

Se escribió y se subió **antes de descargar los caudales de Chile**. Programa congelado: `scripts/hidro/chile_confiabilidad.py`. Refs #631.

## Pregunta

Con pocas estaciones los datos no saben decidir si una variable ayuda o estorba (`RESULTADOS_BALANCE_INFORMACION.md`). ¿Se decide mejor con una confiabilidad fijada antes, **sin mirar
caudales**, que con las reglas estadísticas usuales? La teoría A sigue archivada; esto prueba su reformulación con datos que no se han visto.

## Datos

CAMELS-CL (Alvarez-Garreton y otros, 2018; doi:10.1594/PANGAEA.894885; CC BY 4.0; no se versiona). Archivos: atributos, lluvia TMPA y, después de este documento, caudal en m³/s.
Cuencas: sin gran presa, grado de intervención ≤ 0,10, nieve ≤ 30 % y al menos 4.500 días de registro. Quedan **207 en 25 fajas de 1° de latitud**, antes de exigir 15 años con 300 días.

**Lo que ya se vio:** el archivo de atributos trae columnas calculadas con el caudal (`q_mean`, `Q95` y otras). El programa no las lee. Al explorar el archivo se imprimió por error
`slope_fdc` de seis estaciones; no se usó para nada. El número de días de registro sí se usa para elegir cuencas.

**Respuesta:** ln del caudal de 10 años de retorno, con GEV ajustada a los máximos anuales del caudal **medio diario** (no el pico instantáneo). Modelo base: ln Q con ln área. La variable nueva es ln lluvia.

## Catorce versiones de la lluvia, de buena a inútil

Todas son datos reales. Su confiabilidad condicional λ se calculó sin caudales: la de CR2MET (0,94) con colocación triple entre CR2MET, CHIRPS, MSWEP y TMPA; las demás, por su correlación con ella quitando el área.

| Versión | λ | Versión | λ |
|---|---|---|---|
| CR2MET | 0,94 | TMPA, 365 días al azar | 0,80 |
| CHIRPS | 0,88 | de la cuenca a unos 100 km | 0,75 |
| MSWEP | 0,82 | a unos 300 km | 0,50 |
| TMPA, 19 años | 0,86 | a unos 600 km | 0,04 |
| TMPA, 10 días al azar | 0,66 | a unos 1.000 km | 0,00 |
| TMPA, 30 días al azar | 0,62 | barajada 1 | 0 |
| TMPA, 90 días al azar | 0,77 | barajada 2 | 0 |

## Reglas que compiten

- **Previa (la nuestra):** entra si 1 − (1 − λ·0,163)(n − 3)/(n − 4) > 0. El 0,163 es el R² parcial de la lluvia en las 257 cuencas de **Colombia**; no se ajusta con Chile. Es la fórmula exacta para
  predictores normales, porque la aproximación con 1/n se queda corta con 15 casos.
- **Rivales:** nunca, siempre, F > 1, F > 2, F > 3,84, regresión de cresta con el castigo elegido por validación dejando uno afuera, y un **placebo** (nuestra regla con las confiabilidades repartidas al azar).

## Cómo se mide

1.000 particiones. En cada una, un tercio de las fajas se reserva y se ajusta con n estaciones a más de 50 km de ellas, n = 15, 25, 50 y 75. Se promedia el error cuadrático sobre las 14 versiones.
Intervalos del 95 % remuestreando fajas (10.000 veces). Con menos de 200 particiones posibles en algún n, no evaluable.

## Hipótesis y criterios

- **H1, la cuenta acierta.** El desvío medio entre la ganancia calculada y la observada en las 14 versiones es ≤ 8 puntos con n = 15 y ≤ 6 puntos con 25, 50 y 75, y menor que el de suponer la misma ganancia para todas.
- **H2, la principal.** Con n = 15 **y** 25, la regla previa tiene menos error que **cada una** de las siete rivales (límite superior del intervalo < 0 en las catorce comparaciones).
- **H3, agregar es barato con muchos casos.** Con n = 75 ninguna versión empeora de forma demostrada más de 5 puntos.

Si una falla, se publica igual y no se cambia el criterio.

## Potencia, medida con crecientes inventadas (22 por caso)

| R² parcial de la lluvia en Chile | H1 se cumple | H2 se cumple | H3 se cumple |
|---|---|---|---|
| 0,02 (la lluvia no sirve) | 0 | 0 | 22 |
| 0,18 (como Colombia) | 13 | 2 | 21 |
| 0,32 | 18 | 8 | 21 |
| 0,57 | 20 | 17 | 18 |

**H2 es exigente:** si la lluvia pesa en Chile como en Colombia, lo más probable es que no se confirme aunque la idea sea cierta. Un «no» en ese caso no la refuta. Una primera versión de los umbrales
de H1 y H3 rechazaba la fórmula aun siendo cierta; se corrigió con simulaciones, antes de ver caudales.

## Lo que esta prueba no puede decir

- La mezcla de versiones buenas e inútiles la escogimos nosotros. La ventaja depende de ella; por eso se informa también cada versión por separado.
- Conocer la confiabilidad ayuda a no usar variables malas, y eso es esperable. Lo que se mide es **cuánto** y si le gana a la cresta, que se adapta sola.
- Un país, una variable y una respuesta.

## Calificación en la escala de StructAI, fijada antes

- **3 (publicable, provisional):** solo si H1 y H2 se confirman y la búsqueda de antecedentes no encuentra la misma regla.
- **2 (aporte medido):** si se confirma H1 o H2 sola, o si H2 falla pero el resultado descarta con claridad una regla usada en la práctica.
- **1 (detalle):** en los demás casos.
