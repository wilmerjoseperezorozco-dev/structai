# Preregistro: humedad del suelo antes del aguacero, caudales mínimos y terreno (2026-12-29)

Se sube **antes de abrir el caudal de las cuencas de comprobación**. Programas congelados: `scripts/hidro/balance_diario.py` y `scripts/hidro/balance_hipotesis.py`.

## Datos

CAMELS-COL (Jimenez y otros, CC BY 4.0, [doi:10.5281/zenodo.23598410](https://doi.org/10.5281/zenodo.23598410)): lluvia diaria (CHIRPS 2), temperatura (MSWX), evapotranspiración potencial (Hargreaves) y caudal medio diario, más geología,
suelos, cobertura, clima, relieve y capacidad de uso. **No se abre el archivo 09 (firmas de caudal)**: contiene resultados.

Hay 343 cuencas con catálogo. Se excluyen las que no cuadran con la lluvia (escorrentía mayor de 1,2 veces o menor de 0,1), las que tienen menos de 10 años completos y las de Q95 igual a cero.

## Dos mitades

Las cuencas se reparten por bloques de 2°. En la mitad de **búsqueda** (173 cuencas, 13 bloques) se exploró libremente. La de **comprobación** (170, 12 bloques) está bajo llave: el programa deja su caudal vacío. Cada cuenca de
comprobación se estima solo con cuencas de búsqueda a más de 50 km y de otro río. Los IC 95 % remuestrean bloques de 1°.

## El balance

Un suelo que guarda 100 mm. La lluvia lo llena, la evapotranspiración lo seca en proporción a su humedad y lo que rebosa alimenta un agua subterránea que se vacía en 60 días. De ahí salen dos números antes de cada aguacero:
**déficit** (cuánto le falta al suelo para llenarse) y **caudal lento**. Los dos valores son iguales en todas las cuencas: no se calibran.
Se probaron también 50 y 200 mm, y 30 y 120 días; el resultado cambió poco y se dejó el valor central. Los días sin registro se rellenan con el promedio del mes y no se usan aguaceros con más de 3 faltantes en los 60 días anteriores.

## Hipótesis

**Crecientes.** Unos 4 aguaceros por año (total de dos días), separados más de 7 días. Se predice el mayor caudal de los 4 días, *dentro* de cada cuenca.

- **H1.** Conocer el balance previo (déficit y caudal lento) mejora frente a saber solo el aguacero y la época del año.
- **H2.** El balance mejora frente al índice simple de lluvia previa, que solo necesita lluvia. *Es la que justifica usar evapotranspiración y temperatura.*

**Caudales mínimos** (Q95: el que se supera el 95 % del tiempo).

- **H3.** Agregar la lluvia de los tres meses más secos mejora frente a área y lluvia media anual.
- **H4.** Agregar todo el terreno (regresión cresta con penalización de 100) mejora frente a H3.

**Relaciones con el terreno**, sin el efecto del área, la lluvia media y los meses secos. Las cinco se corrigen juntas (Holm, 5 %).

| | Variable | Con | Signo | En la mitad de búsqueda |
|---|---|---|---|---:|
| H5a | Roca sedimentaria | Caudal mínimo | − | −0,23 |
| H5b | Andisoles (suelos de ceniza volcánica) | Caudal mínimo | + | +0,26 |
| H5c | Roca sedimentaria | Respuesta a la lluvia previa | + | +0,34 |
| H5d | Bosque | Respuesta a la lluvia previa | − | −0,39 |
| H5e | Número de curva | Respuesta a la lluvia previa | + | +0,36 |

El azar se mide asignando a cada cuenca el terreno de otra zona, corrida y reflejada, para conservar el parecido entre vecinas. Una versión anterior con remuestreo daba hasta 10 % de falsas alarmas y se cambió.

*Confirmada:* el IC de la mejora queda sobre 0 (H1 a H4) o la relación pasa Holm (H5). *En contra:* el IC queda bajo 0. Si no, *no concluyente*.

## Potencia, ensayada partiendo en dos la mitad de búsqueda

La prueba real tiene cerca del doble de cuencas, así que estas cifras son bajas. Son optimistas en otro sentido: usan las cuencas donde nacieron las hipótesis.

| | H1 | H2 | H3 | H4 | H5a | H5b | H5c | H5d | H5e |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Se confirma | 100 % | 74 % | 30 % | 28 % | 18 % | 18 % | 46 % | 42 % | 44 % |
| Falsa alarma con terreno ajeno | – | – | – | 3 % | 0 % | 1 % | 0 % | 0 % | 0 % |

**Predicción:** H1 y H2 se confirman; de H5, al menos una. H3 y H4 pueden quedar sin concluir.

## Qué decide

- **H1 y H2 confirmadas:** se propone un índice de humedad previa para alertas y para interpretar crecientes en AquAI. Si H2 falla, se usa el índice simple.
- **H3 o H4 confirmadas:** se propone un estimador de caudal mínimo, con preregistro propio de su intervalo. Ningún motor cambia con este estudio.
- **H5:** son asociaciones. Que haya más bosque y menos respuesta **no prueba** que sembrar bosque reduzca crecientes: relieve, lluvia y uso van juntos.

**Calificación fijada antes:** 1 si se confirma como mucho H1; 2 si se confirman H2, H3 o H4; 3 (provisional) solo si se confirma alguna de H5 y una búsqueda de antecedentes no encuentra lo mismo en Colombia.

## Ya visto y límites

- Los máximos anuales y el caudal medio de muchas de estas estaciones ya se usaron en otros estudios. Los caudales mínimos y los eventos diarios de la mitad de comprobación no se han mirado.
- La evapotranspiración es estimada con temperatura, no medida. El balance es una aproximación, no la humedad real del suelo.
- La lluvia satelital falla en el aguacero concreto, y eso le quita peso al aguacero frente a la humedad previa.
- Hay embalses y captaciones sin marcar. Caudal medio diario, no pico instantáneo. No es riesgo geotécnico: para eso hace falta un inventario de deslizamientos.
