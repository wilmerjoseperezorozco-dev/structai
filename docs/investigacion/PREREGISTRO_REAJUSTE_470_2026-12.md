# Preregistro: reajuste del modelo de área y lluvia con las 470 estaciones de área revisada (#1568)

Escrito el 2026-12-27, antes de correr `scripts/hidro/reajuste_470.py` con datos reales. El código se probó solo con datos sintéticos. Las atribuciones de HydroSHEDS y
CAMELS-COL están en [`PREREGISTRO_CUENCAS_NACIONALES_2026-12.md`](PREREGISTRO_CUENCAS_NACIONALES_2026-12.md).

## Esta prueba no es independiente

Las 470 estaciones ya se usaron. Se conoce el error de M1 en 236 de las 494 y se sabe que las fallas andinas tenían el área inflada, que es justo lo que se corrigió. **El mejor
resultado posible es «coherente con los datos que ya teníamos», no «confirmado con datos nuevos».** No quedan estaciones sin usar en esta fuente.

## Datos y modelo

- Las 470 de `revision_area_estaciones.csv` que no son `area_ajena` ni `dudosa`. No se quita ninguna más, tampoco Gachaneca, Ariguaní ni Totare.
- **M1:** ln Q = a + b ln A + c ln P, sin cambios de forma. **B0:** Q = q · A.
- Crecientes GEV como antes: 30 años o más en las antiguas y 15 o más en las que se agregaron.

## Validación ciega por zonas

Para cada estación se quitan ella, las de su mismo río y las que están a menos de 50 km. Con el resto se ajusta M1 y **también se calcula su intervalo**, repitiendo la validación
ciega adentro. El intervalo de una estación nunca ve su propio error. Los IC se remuestrean por bloques de 1°.

## Hipótesis (T = 10 años)

- **H1.** M1 se equivoca menos que B0: el IC 95 % de la media de |error M1| − |error B0| queda por debajo de 0. *Predicción: se cumple.* Pesa poco, porque ya se había visto.
- **H2.** El intervalo cubre entre 85 y 97 % del total, y **al menos 80 % en cada grupo con 30 o más estaciones**: región (Andina, Pacífica, Caribe y Orinoquia), tercio de área y
  tercio de lluvia. *Predicción: no se cumple*; el grupo que más probablemente falle es el Caribe o la lluvia baja, donde llover más no siempre es crecer más.

La cobertura **total** queda cerca de 90 % casi por construcción, así que no dice nada por sí sola. Lo que puede fallar son los diez grupos.

**Qué tan exigente es H2.** Simulado con aciertos agrupados en el espacio (efecto de diseño de 1,5): pasa el 92 % de las veces si el intervalo cubre 90 % en todas partes, el 59 % si
cubre 87 % y el 7 % si cubre 84 %.

## Qué decide

| H1 | H2 | Consecuencia |
|---|---|---|
| sí | sí | Se propone M1 para la evidencia 1.1.0 (#1562), con la frase «validado con datos reutilizados». Decide una persona; el motor no cambia solo |
| sí | no | M1 sigue como línea base de investigación y su intervalo no se publica. Se dice en qué grupo falla |
| no | – | El motor sigue con B0 y su advertencia |

Si H2 falla no se prueban otras formas del modelo con estas mismas estaciones para hacerlo pasar.

## Control

El código debe reproducir los coeficientes congelados con las 254 de calibración. Si no, se detiene sin leer nada.

## Se informa sin decidir

- El mismo análisis con las 494. Mide cuánto se debe a la limpieza y cuánto al modelo.
- El mismo análisis sin las 151 que no tienen con qué contrastarse.
- Predecir cada región grande sin haber visto ninguna estación de ella.
- Los otros cuatro periodos de retorno.

## Límites

- Quitar 24 estaciones por área equivocada también quita varias de las peores. La revisión no miró crecientes, pero en 5 de ellas el error ya se conocía.
- La lluvia es la media anual, no la de la tormenta. El dato es el máximo horario, no el pico instantáneo. No sustituye el estudio hidrológico de un proyecto.
