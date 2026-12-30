# Resultados: la fórmula de Azzouz en arcillas muy blandas (2026-12-29)

Reglas publicadas antes en [PREREGISTRO_ARCILLAS_MUY_BLANDAS_2026-12.md](PREREGISTRO_ARCILLAS_MUY_BLANDAS_2026-12.md). Se midió una vez, con el programa congelado. Cifras: `packages/motor-geotecnia/validacion/arcillas_muy_blandas_resultados.json`.

**En una frase:** en las arcillas muy blandas de Países Bajos la fórmula se queda corta un 11 %, menos del 20 % que se pedía; **no hay aviso en StructAI**.

| | Resultado | Límites del 95 % | Veredicto |
|---|---|---|---|
| **H1** Se queda corta en las muy blandas (17 zonas) | **1,11 veces** | 1,04 a 1,1996 | **EN CONTRA**, por muy poco |
| **H2** El defecto es propio de las muy blandas (17 y 55 zonas) | **1,37 veces** | 1,22 a 1,53 | **CONFIRMADA** por la regla; ver abajo |

La predicción era «no concluyente» en las dos. Falló en ambas.

## Cómo leer H1

- **El margen es mínimo.** El límite superior es 1,1996 y el umbral 1,2. Ese límite coincide con el valor de una sola zona; la siguiente ya da 1,21. Lo firme es la magnitud, no la etiqueta.
- **«En contra» no significa que la fórmula acierte.** El límite inferior pasa de 1: se queda corta en 13 de 17 zonas, pero poco.
- El 1,37 de la base mundial, sin Finlandia ni Canadá, no se repitió aquí.

## Por qué H2 no se usa

El cociente es alto sobre todo porque en las arcillas **normales** el Cc medido es solo 0,81 veces el calculado. Revisado **después** de medir:

| | Muy blandas | Normales |
|---|---:|---:|
| Ensayos con la pendiente mayor en la última carga | 71 % | **96 %** |
| Razón con cargas finales de 300 kPa o más | 1,17 (10 zonas) | 0,92 (38 zonas) |

Si la curva todavía se empina en la última carga, no se sabe si llegó al tramo recto y el Cc calculado es un mínimo. Eso afecta más a las normales e infla la comparación. Con cargas de 300 kPa o más el cociente baja a 1,27. El veredicto no cambia, porque esto se miró después; pero **no se construye nada sobre él**.

El mismo límite toca a H1. En los 44 ensayos muy blandos donde la pendiente ya había bajado, la razón es 1,22, con solo 5 zonas.

## Lo que se describe, sin veredicto

| Muy blandas | Zonas | Razón | Límites del 95 % |
|---|---:|---:|---|
| Ensayo por cargas | 10 | 1,07 | 0,97 a 1,20 |
| Ensayo de velocidad controlada | 9 | 1,21 | 1,15 a 1,31 |
| Gravedad específica medida | 6 | 1,08 | 1,01 a 1,22 |
| Sin materia orgánica | 5 | 1,06 | 0,99 a 1,21 |
| Pendiente final | 17 | 1,06 | 1,01 a 1,12 |
| Cuadrícula de 5 km | 18 | 1,07 | 0,99 a 1,14 |
| Cuadrícula de 20 km | 12 | 1,17 | 1,06 a 1,20 |

Muestra por muestra, 9 de cada 10 caen entre 0,73 y 1,52 veces lo calculado.

## Qué queda para StructAI

- **Ningún motor cambia y no hay aviso nuevo.** Los motores siguen pidiendo el Cc al usuario.
- **Se retira la frase general** «se queda corta 1,65 veces en arcillas muy blandas». Depende del lugar: 1,11 en Países Bajos, 1,91 en Finlandia y 3,28 en Canadá.
- **Lección práctica:** una fórmula general no reemplaza el ensayo de consolidación, y el ensayo debe cargarse hasta pasar claramente al tramo recto.
- Vale para un solo país. No dice nada de Colombia.
- Estos ensayos ya se vieron: no sirven para confirmar otra fórmula ni otro corte.

## Supuesto que importa

Se tomó la deformación como cambio de altura sobre altura inicial. Si algún laboratorio la hubiera anotado en escala logarítmica, la razón de las muy blandas bajaría hasta 0,88. El registro no lo aclara ensayo por ensayo.

## Comprobación

Un segundo programa, que consulta la base original sin usar el primero, da los mismos 152 y 430 ensayos, las mismas zonas y las mismas razones (1,1138 y 0,8129) y límites.
