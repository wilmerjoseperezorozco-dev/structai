# T0. Estados volumétricos con datos publicados (exploratorio)

Fecha: 23 de diciembre de 2026. Script: `scripts/tierras/explorar_t0.py`. Veredicto: **EXPLORATORIA**. No hubo preregistro.

## Datos

- **Sincelejo:** 46 suelos (26 CH, 13 MH, 4 CL, 2 SC, 1 ML) con humedad y densidad natural. DOI 10.1016/j.dib.2020.106095, CC BY.
- **Wisconsin:** 14 suelos naturales, tablas 4.3, 4.6 y 4.9 del informe WHRP G22-05 (2023). El suelo 7 no tiene densidad en banco. La tabla 4.9 se leyó sobre la imagen de la página, porque el texto extraído sale con las filas corridas.

## 1. Lo medido frente a la tabla típica

Expansión de compactado (Proctor máximo) a banco:

| Clase | n | Medido (media) | Tabla típica WisDOT 2017 |
|---|---|---|---|
| Arena limpia | 2 | 9,9 % | 10–15 % |
| Arena limosa | 5 | 10,5 % | 15–25 % |
| Limo | 1 | 12,4 % | 20–30 % |
| Arcilla | 4 | 3,2 % (de −5,1 a 9,6) | 25–35 % |

El punto medio de la tabla queda por encima en los 12 suelos, 14,4 puntos en promedio. El suelo SW-SM no entra: la tabla no trae esa clase.

**Qué puede explicarlo.** La tabla puede incluir pérdidas, descapote y asentamiento que el ensayo no mide. Por eso no se concluye que la tabla esté mal, sino que mezcla efectos que conviene separar.

De banco a suelto la expansión va de −1 a 58 % (media 23 %). El −1 % es una arena cuyo banco (95 lb/ft³) quedó más suelto que la caja (96).

## 2. Densidad en banco a partir de la humedad

| Modelo | Sincelejo, dejando uno fuera (n = 46) | Wisconsin finos, sin reajustar (n = 5) |
|---|---|---|
| Media | 0,135 | 0,267 |
| Recta `1,886 − 1,661·w` | **0,085** | 0,140 |
| Saturación, S = 0,800 y Gs = 2,70 | 0,103 | **0,080** |

MAE en g/cm³. Los tres modelos quedan por debajo de Wisconsin (sesgo de −0,08 a −0,22).

**Lectura.** La recta aprende el lugar; la fórmula física pierde en casa y se traslada mejor. Con cinco suelos puede ser azar. Pasa a HT2 con datos nuevos.

## 3. Qué no se puede decir

Que estos factores sirvan en Colombia, que la fórmula sea mejor en general o que se pueda reemplazar el ensayo.
