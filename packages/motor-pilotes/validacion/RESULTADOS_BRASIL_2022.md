# Resultados: 168 pruebas de carga de Brasil (#118)

Reglas fijadas antes en [PRERREGISTRO_BRASIL_2022.md](PRERREGISTRO_BRASIL_2022.md). Cifras en `brasil_2022_resultados.json`.

**Veredicto: NO CONCLUYENTE.** El motor calcula menos carga que la medida, pero cuánto menos depende de datos que la base no trae.

| Suelo (fuste / punta) | n | Medido/calculado | IC 95 % | Error medio | Error medio absoluto | Pilotes con cálculo mayor que lo medido |
|---|---|---|---|---|---|---|
| Granular / granular (**principal**) | 22 | 1,72 | 1,40 a 2,16 | −35 % | 39 % | 9 % |
| Arena / arena | 13 | 1,31 | 1,09 a 1,64 | −19 % | 26 % | 15 % |
| Cohesivo / arena * | 26 | 1,25 | 1,10 a 1,42 | −15 % | 27 % | 27 % |
| Cohesivo / limo no plástico * | 11 | 1,26 | 1,00 a 1,57 | −15 % | 32 % | 27 % |
| Cohesivo / cohesivo * | 105 | 1,91 | 1,77 a 2,09 | −43 % | 46 % | 3 % |

\* Exploratorio: usa Su = 5·N60, que **no es del motor**. Con 4 y 6 la razón de los 146 pilotes va de 1,90 a 1,61.

## Qué pesa más

Moviendo un supuesto a la vez en la muestra principal (post hoc):

| Supuesto | Razón medido/calculado |
|---|---|
| Penetración en la capa de punta: 1 m o 10,6 diámetros | **3,26** o 1,72 |
| Energía del SPT: N60 = 1,0·N o 1,4·N | 2,06 o 1,47 |
| Nivel freático: superficie o ausente | 1,46 o 1,88 |
| Peso unitario: 16 o 20 kN/m³ | 1,62 o 1,81 |

En las 16 esquinas la razón va de 1,15 a 4,38: 15 dan «conservador» y una «no concluyente».

## Lectura

1. **El motor no se recalibra.** En la validación CYCU (81 pruebas en suelo granular) la razón fue 0,96. Subir los coeficientes por estos 22 pilotes empeoraría aquella.
2. **La predicción falló en parte:** se esperaba una razón central entre 0,75 y 1,33 y dio 1,72. Acertó en la dispersión alta y en el «no concluyente».
3. El dato que más mueve el resultado es cuánto entra el pilote en la capa de punta.
4. Que el promedio sea conservador no hace seguro cada pilote: en 2 de los 22 el cálculo superó lo medido.

## Límites

- No hay sitio por pilote, así que el intervalo real es más ancho.
- «Hincado» se supuso para todos. Los suelos son de Brasil, muchos residuales: esto no valida el motor para Colombia.
