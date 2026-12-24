# Resultado de EN23: ¿lluvia, San Jorge o Caregato?

Fecha: 2026-12-24. Reglas en el [preregistro](PREREGISTRO_MOJANA_ATRIBUCION_2026-12.md), publicadas antes de extraer la lluvia y el agua de Ayapel. Cálculo: `scripts/satelite/mojana_atribucion_en23.py`; salida: `mojana_atribucion_en23.json`.

## Veredicto: NO CONCLUYENTE

| Regla | Resultado | ¿Pasa? |
|---|---|---|
| 1. Aumento de 2 puntos o más, con IC95 sin el 0 | **+3,2 puntos** [2,0; 4,6]; 88 días antes y 48 después | Sí |
| 2. Rotura falsa en 2018 menor que la mitad (1,6) | **−1,9 puntos** [−2,7; −0,9] | **No** |
| 3. 80 % de los días dentro del rango anterior | Magangué: **56 %**; las otras cuatro, 98 % o más | **No** |

## Qué significa

- **La lluvia y el San Jorge no borran el aumento.** Baja de 3,9 a 3,2 puntos al tenerlos en cuenta.
- **Pero no se le puede atribuir a Caregato.** El agua ya cambiaba unos 2 puntos entre períodos sin rotura. Ese cambio fue hacia abajo, contrario al de 2021, pero muestra que el modelo no recoge toda la variación natural.
- **El Magdalena estuvo más alto** después de la rotura: 7,61 m de media en Magangué contra 6,67 m. Casi la mitad de los días no tiene un día comparable antes, y ahí el modelo extrapola.
- **Ayapel también subió: +13,5 puntos** [10,4; 16,1], con 19 días antes y 35 después. Este dato no decide. Admite dos lecturas: agua de Caregato represada por el San Jorge, o una causa regional ajena a Caregato. El IDEAM reportó además roturas en la margen izquierda del San Jorge.

## Cambios técnicos

El servidor de lluvia limitó el ritmo de descarga. Se pasó a una sola conexión con pausas y se guardó cada mes. No cambió la fuente, las zonas ni las reglas. Diciembre de 2026 no está publicado; los días que lo necesitaran se excluyen.

## Qué lo resolvería

1. Aforo en el boquete y en el San Jorge el mismo día.
2. Días de después con el Magdalena bajo, comparables con los de antes.
3. Fechar las roturas del San Jorge y repetir por separado, con preregistro nuevo.

No se añadirán variables a EN23 para cambiar el veredicto.
