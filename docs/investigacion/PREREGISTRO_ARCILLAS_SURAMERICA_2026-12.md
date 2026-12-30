# Preregistro: ¿las arcillas de Brasil y Venezuela se comportan como las del resto del mundo? (2026-12-29)

Se sube **antes de comparar un solo resultado de Sudamérica**. Programa congelado: `packages/motor-geotecnia/validacion/arcillas_suramerica.py`. Lo calculado hasta ahora: `arcillas_suramerica_mundo.json`, en la misma carpeta.

## Qué se pregunta

Las fórmulas de libro para arcillas salen casi todas de suelos del hemisferio norte. ¿Se equivocan más, o hacia un lado, en Sudamérica?

No es lo mismo que `PRERREGISTRO_ARCILLAS_2026.md` (cuánto cuesta suponer que la arcilla nunca estuvo más cargada), que usó otra base y no comparó regiones.

## Datos

Las dos bases son CC BY 4.0 y no se versionan.

| | Compresibilidad | Resistencia |
|---|---|---|
| Base | CLAY-Cc/6/6203, doi:10.17632/64mwjbfcpy.1 (Ching, Phoon y Wu, 2022) | CLAY/10/7490E, Mendeley f2m3xnzsvz (Ching y Phoon) |
| Fórmula | Cc = 0,40 (e0 − 0,25), Azzouz et al. (1976) | su movilizada = 0,22 σ'p, Mesri |
| Se compara dentro del mismo | tramo de relación de vacíos (cortes 0,35; 0,7; 1; 1,5; 2,5) | tipo de ensayo |
| Resto del mundo | 130 zonas, 2.377 muestras | 153 zonas, 1.859 muestras |
| Sudamérica | **8 zonas de Brasil**, 253 muestras | **7 zonas: 3 de Brasil y 4 de Venezuela**, 82 muestras |

- **Zona:** país y lugar tal como los trae la base, con 3 muestras o más.
- **Fuera:** muestras remoldeadas, sin país o sin lugar, copias exactas, e0 menor que 0,35 y el grupo «Greece or USA», que por país y tamaño parece la muestra con que se ajustó Azzouz.
- **Colombia no entra:** 5 muestras de compresibilidad, todas de Medellín y sin relación de vacíos, y ninguna de resistencia. Tampoco entra en la referencia ningún otro país de Sudamérica.

**Qué se ha visto:** la referencia mundial completa y, de Sudamérica, solo entradas: cuántas muestras, dónde, relación de vacíos, plasticidad y tipo de ensayo. **Qué no:** ningún Cc ni ninguna resistencia de Sudamérica. Una prueba automática lo comprueba para lo publicado aquí.

**Lo que ya se sabía** por buscar literatura: se han publicado Cc cercanos a 1,9 en Recife y arcillas de Río más compresibles que otras. Las hipótesis no nacen a ciegas en ese punto.

## Lo que ya enseñó el resto del mundo

- La fórmula de Azzouz acierta en la mediana hasta e0 = 1,5, pero con e0 mayor que 2,5 el Cc medido es **1,65 veces** el calculado, en todas partes. Comparar a Brasil solo con la fórmula llamaría «sudamericano» a un defecto mundial. Por eso se compara con zonas del mundo de la misma relación de vacíos.
- **Que un país se aparte es común.** Con este mismo contraste se apartan (p ≤ 0,05) 1 de 4 países en compresibilidad (Canadá) y 3 de 8 en resistencia (Canadá, Italia y Noruega).

## Cómo se mide

1. A cada muestra se le calcula medido / fórmula, y se divide por la mediana mundial de su clase (cada zona pesa igual).
2. Desfase de una zona: la mediana de sus muestras. **Una zona, un voto.**
3. **S:** la mediana de los desfases de las zonas sudamericanas.
4. El valor p sale de 20.000 grupos de zonas del mundo sorteadas con las mismas clases. Semilla 20261229.
5. **Cobertura:** qué parte de las muestras cae en la banda mundial del 90 % de su clase, promediada por zona.

## Hipótesis

| | Enunciado | Se confirma si |
|---|---|---|
| **H1** (principal) | El Cc de Brasil se aparta del mundo a igual relación de vacíos | p ≤ 0,05 y diferencia de 1,2 veces o más, hacia cualquier lado |
| **H2** | La banda de error mundial sirve en Brasil para Cc | Cobertura de 80 % o más. **En contra** si es menor y p ≤ 0,05 |
| **H3** | La resistencia de Brasil y Venezuela se aparta del mundo a igual tipo de ensayo | Como H1 |

Si H1 o H3 no pasan, el veredicto es **no concluyente**, nunca «son iguales»: hay pocas zonas. Cada una se informa por separado.

**Aunque H1 pase, no se dirá que Sudamérica es especial** sin contar al lado cuántos países de control se apartan tanto o más. Tampoco se dirá «Sudamérica» por H1 ni H2: son solo de Brasil.

Solo se describen, sin cambiar veredictos: muestras con sitio identificado, e0 de 1 o más, sin suelos residuales ni la arcilla de Brasilia, y solo veleta.

## Lo que se espera

H1 no concluyente, con Brasil algo más compresible (1,0 a 1,3 veces). H2 pasa justa. H3 no concluyente.

## Potencia

| Diferencia real | H1 la vería | H3 la vería |
|---|---:|---:|
| 1,2 veces | 32 % | 21 % |
| 1,35 veces | 80 % | 56 % |
| 1,5 veces | 96 % | 80 % |
| 1,75 veces | 99,9 % | 99 % |

En H2, grupos de zonas del propio mundo dan en promedio 87 % de cobertura, y el 5 % más bajo queda en 72,5 % o menos.

## Qué se hace con el resultado

- **Si H1 o H3 pasan hacia el lado inseguro** (más compresible o menos resistente): se propone un aviso cuando se use una fórmula de libro en esa clase de suelo. Los motores de hoy piden Cc y resistencia al usuario; no los estiman.
- **Si H2 pasa:** la banda mundial se puede ofrecer como incertidumbre de una estimación, dicho que se probó en Brasil y no en Colombia.
- **Si nada pasa:** se publica igual. No se probarán otras fórmulas ni cortes con estas zonas hasta que alguno pase.
- No se ajusta ninguna constante. El ensayo de laboratorio sigue siendo el que manda.

## Límites

- 172 de las 253 muestras de Brasil no dicen de qué estudio vienen. Entre ellas están las de Santos, cuya relación de vacíos (1,45 como máximo) parece baja para sus arcillas marinas.
- Hay suelos distintos bajo la palabra «arcilla»: marinos blandos (Jacarepaguá, Recife), residuales (Minas Gerais) y porosos lateríticos (Brasilia).
- La base ya convirtió las resistencias a «movilizada» con las reglas de sus autores.
- Las fórmulas se tomaron de tablas publicadas en fuentes secundarias; no se consultaron los artículos originales de Azzouz ni de Mesri. Como todo se compara con el mundo, el coeficiente exacto casi no influye en H1, H2 ni H3.
- Los valores p no incluyen la incertidumbre de la referencia mundial, que tiene 130 y 153 zonas.
