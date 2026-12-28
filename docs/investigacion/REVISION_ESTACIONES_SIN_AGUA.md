# Las 15 estaciones a las que les falta agua: en 9 el área es de otro río (#1568)

Revisión manual del 2026-12-27 de las 15 estaciones **en uso** donde sale menos del 10 % de la lluvia. **No se usaron crecientes para decidir**, solo coordenadas,
nombres, áreas, caudal medio de las vecinas y fuentes públicas. Detalle por estación: `scripts/hidro/revision_falta_agua.csv`.

| Clase | Estaciones | Cuáles |
|---|---:|---|
| El área es de un río vecino más grande | **9** | Chenche, Meche, Calenturitas, Sate, Mendarco, Los Micos, Cay, Campanario, Palo |
| Agua regulada o captada | 2 | Gachaneca, Ariguaní |
| Dos registros que se contradicen en el mismo punto | 1 | Totare |
| Sin resolver | 3 | Bedón, Pechelín, Pozo Hondo |

Por conjunto: de las 8 de calibración, 5 tienen el área de otro río; de las 6 nuevas, 4; la única aparte queda sin resolver.

## Qué significa

- **El error principal es nuestro.** La regla de ubicación prefiere el cauce más grande cercano, y en una quebrada junto a un río elige el río.
- **CAMELS-COL también se equivoca:** Meche y Calenturitas. Sirve de referencia, pero no es la verdad.
- Los números congelados de M1 y B0 se ajustaron con al menos 5 áreas equivocadas entre 254. Los veredictos publicados no se cambian; son de esos datos.

## Una regla automática que no funcionó

Se probó marcar **todas** las estaciones con coordenada redondeada al minuto, o con área igual a la de una vecina de otra corriente (`revision_ubicacion.py`).
Contra CAMELS-COL no distingue: hay áreas mal por más de 2 veces en 3 de 26 al minuto frente a 23 de 317 precisas, y en 1 de 26 gemelas frente a 25 de 317.
Dos estaciones vecinas pueden tener áreas parecidas sin que ninguna esté mal. **No se debe usar para excluir.**

## Qué falta antes de volver a ajustar

Estas 15 se eligieron porque les falta agua, y eso está ligado a crecientes bajas. Corregir solo estas favorecería al modelo. Hay que revisar con el mismo
criterio **todas** las estaciones en uso, sin mirar el error de cada una, y después escribir el preregistro. La revisión completa ya está en
[`REVISION_RED_ESTACIONES.md`](REVISION_RED_ESTACIONES.md).

## Fuentes

- Calenturitas: [Minambiente, plataforma colaborativa](https://www.minambiente.gov.co/?p=51787).
- Gachaneca: [fallo de la Rama Judicial sobre el distrito de Samacá](https://www.ramajudicial.gov.co/documents/2216525/46686351/00020200005100.pdf/25eb5f01-3741-4d0a-95b9-3ff3a237fb32).
- Ariguaní: [El Heraldo, regulación](https://www.elheraldo.co/cesar/regulacion-permanente-del-ariguani-es-imposible-corpocesar-189562) y
  [El Heraldo, desvíos](https://www.elheraldo.co/cesar/2016/02/04/en-plena-crisis-por-sequia-particulares-desvian-rios-241876/).

Estas fuentes se leyeron como resumen de buscador, no completas.
