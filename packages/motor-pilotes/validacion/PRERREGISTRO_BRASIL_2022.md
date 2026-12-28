# Prerregistro: contraste con 168 pruebas de carga de Brasil (#118)

Escrito el 2026-12-24, **antes** de correr el motor sobre estos datos.

- **Datos:** Gomes (2022), Zenodo 6600964, licencia CC BY 4.0. Los archivos no se versionan.
- **Ya visto antes de escribir esto:** la mediana de calculado/medido de los cuatro métodos que trae la base (Décourt-Quaresma 0,60; Meyerhof 0,78; Aoki-Velloso 0,62; Teixeira 0,26). No se había corrido el motor.
- **No es una calibración.** Los coeficientes del motor salen del CCP-14 y no se tocan, cualquiera que sea el resultado.

## Qué trae y qué falta

La base trae N medio en el fuste y en la punta, tipo de suelo, longitud, diámetro y capacidad medida (NBR 6122). **Faltan** el nivel freático, los pesos unitarios, la energía del SPT, la resistencia Su, el sitio y el tipo de pilote de cada fila. Dos de sus tres fuentes son de pilotes prefabricados hincados: se supone «hincado» y se declara.

## Muestra y supuestos

| | Central | Rango físico |
|---|---|---|
| N60 / N reportado | 1,2 (energía ≈ 72 %) | 1,0 a 1,4 |
| Peso unitario (kN/m³) | 18 | 16 a 20 |
| Nivel freático | mitad del pilote | superficie a ausente |
| Penetración en la capa de punta | 10,6 diámetros (límite de Meyerhof) | 1 m a 10,6 diámetros |

- **Principal:** fuste y punta granulares (nombre que empieza por «Areia», o «Silte Arenoso»), método SPT del motor. «Silte Arenoso» entra como limo no plástico.
- **Exploratorio:** el resto, con Su = 5·N60 kPa en los suelos arcillosos (rango 4 a 6). **El motor no hace esa conversión**: es un supuesto externo, así que mide el supuesto junto con el motor.

## Medidas y criterio

- λ = medido / calculado: media geométrica, IC 95 % por remuestreo de pilotes y COV. Además, error medio y error medio absoluto en porcentaje.
- Veredicto con la misma regla de `cycu_2025.py`, solo para la muestra principal.
- El veredicto **solo vale si se mantiene** en todas las esquinas del rango físico. Si cambia, el resultado es «NO CONCLUYENTE: depende de datos que la base no trae».
- Se informa por tipo de suelo sin veredicto. Con menos de 10 pilotes solo se da el número de casos.
- El remuestreo por pilote ignora que varios comparten sitio: el intervalo real es más ancho.
- **Predicción:** por la validación CYCU, λ entre 0,75 y 1,33 con COV mayor que 0,4, y NO CONCLUYENTE al recorrer el rango.
