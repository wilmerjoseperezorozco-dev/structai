# Preregistro: confiabilidad intermedia y cambio de signo, en Brasil y Estados Unidos (2026-12-29)

Se subió **antes de descargar los caudales** de ambos países. Programas congelados: `scripts/hidro/brasil_confiabilidad.py` y `scripts/hidro/eeuu_confiabilidad.py`.
Sigue a [`RESULTADOS_CONFIABILIDAD_CHILE.md`](RESULTADOS_CONFIABILIDAD_CHILE.md), que dejó dos huecos: no había lluvias de confiabilidad intermedia y el cambio de signo se vio después.

## Por qué dos países

| | Brasil | Estados Unidos |
|---|---|---|
| Datos | CAMELS-BR 1.2 (CC BY 4.0) | CAMELS 1.2 (CC BY 4.0) y picos anuales del USGS (dominio público) |
| Cuencas elegibles | 586 en 54 celdas de 3° | 548 en 80 celdas de 3° |
| Productos de lluvia | Cinco: permite medir la confiabilidad | Uno (Daymet): su confiabilidad, 0,95, es un **supuesto** |
| Variación de la lluvia | Poca: el efecto será pequeño | Mucha: más potencia |
| Respuesta (10 años) | Caudal medio diario | Pico instantáneo |

Filtros. Brasil: regulación ≤ 10 %, uso consuntivo ≤ 5 % y área ≤ 50.000 km². Estados Unidos: nieve ≤ 30 %. Ambos: al menos 15 años.

## Quince versiones de la lluvia por país, con λ calculada sin caudales

- **Brasil:** CHIRPS 0,99; MSWEP 0,88; ERA5-Land 0,77; de otra cuenca a 100 km 0,73; 200 km 0,59; 300 km 0,29; 400 km 0,18; 600 km 0,08; 1.500 km 0; ventanas al azar de 30 días 0,10, de 90 días 0,34 y 0,22,
  y de 180 días 0,23; dos barajadas 0.
- **Estados Unidos:** Daymet 0,95; de otra cuenca a 50 km 0,85; 100 km 0,76; 200 km 0,67; 300 km 0,58; 450 km 0,44; 600 km 0,23; 800 km 0,05; 1.000, 1.300, 1.600, 2.000 y 2.500 km 0; dos barajadas 0.

## La regla, mejorada con lo que falló en Chile

En Chile se copió el R² de Colombia (0,16) y salió 0,72. Ahora se transporta el **exponente** de la lluvia (1,016) y el residuo (0,693) de 470 estaciones de Colombia, y el R² se calcula con la variación de la lluvia de cada país,
sin caudales. Aplicada hacia atrás daba 0,67 en Chile. **Pronóstico: 0,08 en Brasil y 0,26 en Estados Unidos.** La variable entra si 1 − (1 − λ·R²)(n − 3)/(n − 4) > 0.

Rivales: nunca, siempre, F > 1, F > 2, F > 3,84, cresta, placebo y la costumbre de exigir λ ≥ 0,7.

## Hipótesis

1.000 particiones, un tercio de las celdas reservado, ajuste a más de 100 km, n = 25, 50, 100 y 150. Intervalos remuestreando celdas.

- **H1.** Desvío medio de la cuenta ≤ 6 puntos en los cuatro n y menor que suponer la misma ganancia para todas. *Ambos países.*
- **H2.** La regla no pierde más de 1 punto frente a ninguna de las ocho rivales con n = 25 y 50, y con n = 25 les gana a «siempre» y a F > 3,84. *Principal en Estados Unidos; se repite en Brasil.*
- **H3.** El R² pronosticado sin caudales acierta a ±0,10. *Ambos países.*
- **H4.** Con n = 100, las lluvias lejanas de confiabilidad ≤ 0,10 dañan más que las barajadas. *Principal en Estados Unidos; en Brasil con las de 400, 600 y 1.500 km.*
- **H5.** Sacar las variables cuya pendiente cambia de signo entre tres zonas de ajuste (interacción con p < 0,05) da menos error que dejarlas, con n = 100 y 150. *Principal en Estados Unidos; se repite en Brasil.*

**Esperamos que H5 falle.** Con los datos ya vistos de Chile (`scripts/hidro/chile_signo.py`) la alarma marca las lluvias dañinas el 53 a 65 % de las veces, pero también marca 67 a 79 % de las veces la de 100 km, que ayudaba 56 %.
Se prueba igual porque es la hipótesis que nació allí.

## Potencia, con crecientes inventadas (7 por caso)

| País y R² parcial real | H1 | H2 | H3 | H4 | H5 |
|---|---|---|---|---|---|
| Estados Unidos, 0,01 | 0 | 0 | 0 | 0 | 4 |
| Estados Unidos, 0,19 | 7 | 6 | 4 | 0 | 0 |
| Estados Unidos, 0,37 | 7 | 5 | 3 | 0 | 0 |
| Estados Unidos, 0,24 con cambio de signo sembrado | 7 | 5 | 7 | 0 | 0 |
| Estados Unidos, 0,14 con zonas muy distintas | 4 | 1 | 3 | 0 | 0 |
| Brasil, 0,07 | 3 | 1 | 7 | 0 | 0 |
| Brasil, 0,15 | 7 | 2 | 6 | 0 | 0 |

Lectura: **H2 tiene poca potencia en Brasil** y un «no» allí dice poco. H4 no se cumplió casi nunca en lo simulado, ni sembrando el cambio de signo: un «no» no la refuta, y un «sí» indicaría algo que nuestras simulaciones no
contienen. Una primera versión de H2 exigía ganarle a todas las rivales; se cambió porque no se cumplía nunca, ni siendo cierta la idea.

## Lo ya visto

Atributos y lluvia de los dos países, sin ninguna columna de caudal. El archivo de atributos hidrológicos de Brasil está en el disco y solo se le leyó el encabezado; el de Estados Unidos no se descargó.

## Calificación fijada antes

- **3 (publicable, provisional):** H1 y H3 confirmadas en los dos países, H2 en Estados Unidos, y ningún antecedente con la misma regla.
- **2:** alguna de ellas, pero no todas. **1:** ninguna.
- H4 y H5 no suben la nota; si H5 falla, la regla del signo se descarta por escrito.
