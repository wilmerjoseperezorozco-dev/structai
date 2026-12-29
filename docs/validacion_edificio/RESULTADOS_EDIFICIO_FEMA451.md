# Resultados: el edificio de FEMA 451 contra el motor 3D

Reglas: [PREREGISTRO_EDIFICIO_FEMA451.md](PREREGISTRO_EDIFICIO_FEMA451.md), publicadas antes de calcular (commit 61cbbac8). Datos: `resultados_fema451.json`. Issue #1588.

## Resultado

La mecánica del motor reproduce el edificio. **El reparto de la losa a las vigas no: era un defecto, del lado inseguro, y se corrigió.**

| Etapa | Resultado |
|---|---|
| E1 periodo aproximado, k y fuerzas por piso | Pasa. Fx a menos de 0,7 % en los 12 pisos |
| E2 periodo N-S | Pasa: 1,72 s contra 1,78 (−3,3 %) |
| E3 derivas N-S | **11 de 12 pasan** (−7,5 a −9,3 %); el piso 10 no: −10,5 % |
| E4 índice de estabilidad | Pasa: menos de 1 % |
| E5 carga de la losa en las vigas | **No pasa:** la viga del Marco 1 recibía 33 % de su carga y la interior de 40 ft, 62,5 % |
| E6 momentos nominales, probables y cortantes por capacidad | Pasa: 13 valores a menos de 0,3 % |
| E7 columna | Resistencia y separación por hx pasan. **La separación por Ash no:** −3,6 % |
| E8 cortante del nudo | Pasa: 560,5 kip |
| E9 factor k | Pasa: +0,5 % |

## Por qué no pasó cada una

**E5, defecto del motor (sospecha S1).** Siempre se repartía la losa en dos direcciones, a 45°. El edificio tiene viguetas en una. Ahora el proyecto declara `losa`: `dos_direcciones`, `una_x` o `una_y`; con
`una_x` las cuatro cargas publicadas salen exactas. Si no se declara, se conserva el reparto a 45° y sale una advertencia.

**Momento de la losa a 45°, defecto del motor (sospecha S2).** El triángulo o trapecio se cambiaba por una uniforme de igual total. En un panel cuadrado, el momento de empotramiento de la losa quedaba en 80 % del exacto.
Ahora el marco recibe el triángulo o el trapecio, y el momento, el cortante y la deflexión dentro del vano usan la misma carga. Se comprobó contra tablas, contra integración numérica y contra PyNite.

**E3, diferencia de modelo.** La fuente incluye la deformación por cortante de las barras; `Portico3D`, no. Al agregarla (cálculo exploratorio, posterior) el periodo da 1,775 s y las derivas quedan entre −1 % y −4 %.
No se activó: el motor de edificio trabaja con longitudes entre ejes y vigas rectangulares, que dan 2,05 s con inercia bruta. Esa idealización es más flexible que la publicada, del lado seguro para derivas en este edificio.

**E7, norma y área de barra.** La NSR-10 mide bc hasta el borde exterior del estribo (27 in) y la fuente hasta su eje (26,5): −1,9 %. El motor usa π·d²/4 para la barra #4 (126,7 mm²) y no el área nominal (129): −1,8 %.
Las dos piden un poco más de estribo. No se cambió.

## Cuánto importa

Medición exploratoria: 240 edificios al azar del corpus de diciembre, todos con diseño que cumplía, verificados otra vez con las mismas secciones (`scripts/validacion/efecto_losa_1588.py`).

| Zona sísmica | Edificios | Siguen cumpliendo, losa en dos direcciones | Una dirección, viguetas en x / en y | Acero, mediana (dos direcciones) |
|---|---|---|---|---|
| Baja | 74 | 40 | 34 / 41 | +6,2 % |
| Intermedia | 77 | 68 | 63 / 63 | +3,6 % |
| Alta | 89 | 88 | 84 / 87 | +2,0 % |
| Todas | 240 | **196** | 181 / 191 | +3,0 % |

El momento negativo máximo de las vigas sube 8 % en la mediana. El acero es la mediana entre los que siguen cumpliendo. Eran diseños optimizados al límite, así que un aumento pequeño basta para que dejen de cumplir: el
porcentaje no se puede trasladar a edificios reales.

## Consecuencias

- Los corpus sintéticos, los subrogados y los estudios de confiabilidad, viento y cimentación se calcularon con el reparto anterior. Sus vigas llevan menos momento de gravedad que el correcto, sobre todo en zona baja.
  **No se han repetido**; sus cifras valen para el modelo con que se hicieron.
- Todo diseño de edificio 3D hecho antes de este cambio debe volverse a calcular.

## Qué no prueba

- Un solo edificio y de otra norma. No toca viento, torsión, la dirección E-W, muros ni cantidades.
- Los materiales, las masas y las fuerzas se dieron iguales a los publicados: se prueba el cálculo, no la elección de esos datos.
- En una dirección se supone que las vigas paralelas a las viguetas solo llevan su peso; la franja de losa vecina no se les asigna.
