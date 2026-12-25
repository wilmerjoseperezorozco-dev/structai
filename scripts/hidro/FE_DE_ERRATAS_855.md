# Fe de erratas: cobertura del IC90 de la regionalización de caudales (#855)

`regionalizacion_validacion.py` define el residuo como ln(observado) − ln(predicho), pero medía la cobertura con los límites
`predicho − q95` y `predicho − q05`. Lo correcto es `predicho + q05` y `predicho + q95`. Con residuos simétricos da igual; aquí no lo son
(B0 a 10 años: −1,71 y +3,23).

Se repitió el estudio completo con la misma semilla y las mismas 257 estaciones. **Solo cambian las coberturas**: los factores de
error, los sesgos, las ecuaciones, la prueba confirmatoria y los intervalos salen idénticos.

Cobertura (%) publicada → corregida, con 257 estaciones en 50 bloques:

| Modelo | T = 2 | T = 5 | T = 10 | T = 25 | T = 50 |
|---|---:|---:|---:|---:|---:|
| B0 | 88,7 → 87,5 | 88,7 → 87,2 | 89,9 → 87,9 | 89,1 → 87,5 | 90,3 → 87,5 |
| B1 | 87,9 → 84,4 | 87,9 → 85,6 | 88,7 → 85,2 | 88,7 → 85,2 | 86,8 → 87,2 |
| M1 | 89,1 → 86,0 | 88,7 → 87,5 | 87,9 → 87,2 | 87,9 → 86,4 | 87,9 → 88,3 |
| M2 | 86,4 → 87,9 | 85,2 → 87,9 | 85,6 → 87,9 | 86,0 → 87,5 | 87,5 → 87,9 |
| M3 | 84,8 → 86,4 | 84,0 → 87,5 | 83,7 → 87,5 | 83,7 → 88,3 | 85,2 → 87,5 |

## Qué cambia en las conclusiones

- La frase «B0 está mejor calibrado que M2» **no se sostiene**: a 10 años los dos cubren 87,9 %.
- Todos quedan un poco por debajo del 90 % nominal. Es cobertura empírica de una validación espacial, no un intervalo garantizado.
- La elección de B0 no dependía de la cobertura sino de que M2 no lo mejora de forma significativa, y eso no cambia.

## Lo que queda pendiente

`packages/motor-aquai/src/caudal_regional.py` informa la cobertura anterior (0,89 a 0,90) en `cobertura_ic90_validacion`. El
intervalo que entrega el motor está bien construido (usa `q05` y `q95` con su signo); lo desactualizado es ese dato. El archivo
y el informe `RESULTADOS_REGIONALIZACION_CAUDALES.md` están atados por huella al paquete de evidencia `caudal_regional@1.0.0`, así que
corregirlos exige una versión nueva del paquete con revisión humana (#1562).
