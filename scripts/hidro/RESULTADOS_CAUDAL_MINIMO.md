# Resultados: intervalo del caudal mínimo Q95 en ríos sin aforo (2026-12-29)

Preregistro: [`PREREGISTRO_CAUDAL_MINIMO_2026-12.md`](../../docs/investigacion/PREREGISTRO_CAUDAL_MINIMO_2026-12.md), subido en `0987f3e9` antes de leer el caudal diario. Una corrida, con las constantes congeladas.

**En una frase:** el intervalo del 90 % cubrió el **90,1 %** en 161 estaciones del IDEAM que no se habían usado, y no bajó de 85 % en ningún grupo grande.

De las 182 previstas salieron 15 con menos de 10 años completos y 6 con un área imposible.

| Hipótesis | Resultado | Veredicto |
|---|---|---|
| **H1.** Cubre entre 85 y 97 % | 90,1 % [83,6; 95,6] | **CONFIRMADA** |
| **H2.** Al menos 80 % en cada grupo de 30 o más | El peor cubre 85,2 % | **CONFIRMADA** |
| **H3.** Los tres meses secos bajan el error | −0,050 [−0,118; +0,021] | NO CONCLUYENTE |

| Grupo | n | Cubre | | Grupo | n | Cubre |
|---|---:|---:|---|---|---:|---:|
| Andina | 89 | 87 % | | Área baja | 54 | 87 % |
| Pacífica | 30 | 97 % | | Área media | 53 | 89 % |
| Caribe* | 27 | 93 % | | Área alta | 54 | 94 % |
| Orinoquía* | 11 | 91 % | | Lluvia anual baja | 54 | 85 % |
| Amazonía* | 4 | 100 % | | Meses secos: tercio más seco | 54 | 89 % |

\* Menos de 30 estaciones: no decide. Al Caribe le faltaron tres, así que allí **no quedó comprobado por separado**. El motor lo avisa.

## Lo que hay que decir

- **El error típico es de 1,67 veces.** Sirve para saber el orden de magnitud y dónde aforar primero, no para diseñar.
- **Los tres meses secos no mostraron ventaja clara aquí.** El factor típico es igual al de usar solo la lluvia anual (1,66). La mejora se había confirmado antes en otras 145 cuencas (16,9 %). Se conserva la fórmula preregistrada; la ventaja es pequeña.
- **Falla más hacia el lado peligroso.** En 8 de cada 100 ríos el caudal real quedó por debajo del límite inferior, y en 2 por encima del superior.
- **Los ríos vecinos ayudan.** En las 93 estaciones de otro río cubre 86 %. Solo 10 están además a más de 50 km: cubre las 10, pero son muy pocas para concluir.
- Ninguna de las 161 se seca. El motor **se abstiene** en ríos intermitentes.

## Búsqueda de fallas

`scripts/evaluacion/adversarial/buscar_fallas.py --solo caudal_minimo` (semilla 7, 20.000 evaluaciones por función y estrategia):

- Crece con el área, la lluvia anual y los meses secos: sin violaciones.
- Un salto confirmado: el límite superior baja 47 % al cruzar 50 mm en los meses secos, porque ahí cambia la clase. El valor central no salta. Entre 45 y 55 mm se marca `en_borde_dominio`.
- En cuencas muy lluviosas el límite superior podía pasar de toda la lluvia. Se recorta a ese tope y se avisa. No cambia la cobertura: el caudal que se supera casi siempre no puede ser mayor que la lluvia.

## Estado propuesto

**CANDIDATA.** Pasarlo a VIGENTE lo decide una persona. Paquete: `docs/evidencia/motor-aquai/caudal_minimo@1.0.0.json`.

No es el caudal ambiental ni el ecológico, no es el 7Q10 y no reemplaza el aforo ni el estudio que exija la autoridad ambiental.

Datos: CAMELS-COL, Jimenez y otros, [doi:10.5281/zenodo.23598410](https://doi.org/10.5281/zenodo.23598410), CC BY 4.0; `caudal_minimo_calibracion.csv` es una tabla derivada. HydroSHEDS (Lehner, Verdin y Jarvis, 2008). Series del IDEAM: solo se publican totales.
