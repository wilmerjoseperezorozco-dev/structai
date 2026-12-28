# Tamiz municipal: suelos, vivienda y emergencias (exploratorio)

Fecha: 23 de diciembre de 2026. Script: `scripts/investigacion/tamiz_municipal.py`. Veredicto: **EXPLORATORIA**.

## Diseño

- 916 municipios con 10 eventos o más, UNGRD 2019–2024. 31 departamentos.
- 10 factores (suelos IGAC, material vulnerable SISBÉN, Aa de la NSR-10) por 6 resultados: la **proporción** de cada tipo de evento y las vías averiadas por evento.
- Correlación de rangos dentro del departamento.
- La mitad de los departamentos descubre; la otra mitad confirma. Reglas fijadas antes de calcular. El control por pendiente se agregó después: es post hoc.

## Resultado

De 60 pares, 19 pasan el tamiz y 18 se repiten en el segundo grupo. Cuatro son la propia pendiente; el más fuerte es pendiente fuerte y movimientos en masa: 0,52 [0,38; 0,61]. De los otros 14, seis conservan un efecto con el intervalo fuera de cero al descontar la pendiente:

| Factor | Resultado | Segundo grupo | Sin pendiente |
|---|---|---|---|
| Suelo inundable | Inundación | 0,35 | 0,17 [0,06; 0,30] |
| Suelo inundable | Movimientos en masa | −0,38 | −0,16 [−0,20; −0,08] |
| Mal drenaje | Inundación | 0,36 | 0,14 [0,04; 0,24] |
| Material vulnerable (SISBÉN) | Vías averiadas | 0,23 | 0,15 [0,03; 0,23] |
| Suelo ándico | Movimientos en masa | 0,25 | 0,13 [0,01; 0,24] |
| Aa | Crecientes | 0,16 | 0,12 [0,06; 0,17] |

Los intervalos salen de 300 remuestreos por departamento y no están corregidos por comparaciones múltiples.

## Lectura

- **La pendiente es la línea base.** Un índice municipal nuevo tiene que superarla.
- **Lo que queda es pequeño.** Un efecto de 0,12 a 0,17 sirve para formular preguntas, no para decidir sobre un municipio ni un lote.
- **Aa y crecientes no es causa y efecto.** Aa marca zonas de montaña que la pendiente del suelo no describe del todo.
- **Son proporciones.** Si suben las inundaciones bajan los demás eventos; por eso los signos opuestos no son hallazgos separados.
- Los suelos con carácter vértico no mostraron relación con las vías averiadas al descontar la pendiente ([−0,17; 0,03]). Aquí no hay apoyo para un índice de daño vial por arcillas expansivas.

## Siguiente paso posible

Preregistrar «suelo inundable mejora a la pendiente para anticipar la proporción de inundaciones» y probarlo con eventos de 2025 en adelante, que todavía no están en la base.
