# EN1: El Niño no reduce más la lluvia en la llanura costera que en la serranía

Fecha: 2026-12-23. Protocolo: [preregistro, sección 4](PREREGISTRO_ENSO_TERRITORIO_2026-12.md), publicado en el commit `1fddd4fc` antes de calcular. Issue #1479.

## Veredicto: NO CONFIRMADA

En años El Niño, la lluvia de junio a mayo cae casi lo mismo en los dos terrenos. La hipótesis pedía al menos 5 puntos de diferencia.

| Prueba | Municipios (plano / serranía) | Lluvia en El Niño: plano | Serranía | Diferencia Δ | IC95 | p (Holm) |
|---|---|---|---|---|---|---|
| Caribe | 25 / 47 | −14,2 % | −13,7 % | −0,5 puntos | [−2,3; +1,4] | 0,62 |
| Atlántico | 9 / 7 | −14,4 % | −15,5 % | +1,2 puntos | [−2,5; +5,0] | 0,72 |

- Los porcentajes comparan 15 años El Niño con el promedio de 12 años neutros de cada municipio.
- El intervalo deja por fuera la diferencia de 5 puntos en las dos pruebas. No es falta de datos: a esta escala, un efecto de ese tamaño queda descartado.
- En Atlántico el signo es incluso el contrario, aunque compatible con cero.

## Lo que sí se vio

**La sequía es pareja.** El Caribe pierde cerca del 14 % de la lluvia anual en un año El Niño promedio, en llanura y en serranía. Ordenar municipios por relieve no sirve para decidir dónde va a faltar más lluvia.

**Las dos mitades del año van en sentido contrario** (descriptivo, sin corrección por comparaciones múltiples):

| Meses | Plano | Serranía | Diferencia | IC95 |
|---|---|---|---|---|
| Junio a noviembre | −15,8 % | −13,7 % | −2,2 puntos | [−4,2; −0,1] |
| Diciembre a mayo | −8,8 % | −13,6 % | +4,8 puntos | [+0,0; +9,5] |

La idea original se parece a lo que ocurre de junio a noviembre, pero con menos de la mitad del tamaño propuesto. En esos meses el chorro del Caribe se fortalece durante El Niño, así que el debilitamiento de los alisios no lo explicaría. Es una pista para una hipótesis nueva con pluviómetros, no un resultado.

**La Niña** tampoco separa los terrenos: +15,3 % en plano y +12,7 % en serranía (Δ = +2,6 puntos, sin intervalo calculado). En Atlántico el signo se invierte.

Mover el límite de la costa a 40 u 80 km no cambia la conclusión (−1,3 y −0,1 puntos; ambos intervalos incluyen cero).

## Límites

- **Municipio, no microcuenca.** Varios municipios de «serranía», como Manatí o Montería, tienen mucha llanura. Eso acerca los dos grupos y puede esconder un contraste local.
- **CHIRPS suaviza.** Sus celdas miden unos 5 km y mezclan satélite con pocas estaciones. No ve bien la lluvia de brisa.
- **Exposición previa.** El efecto de El Niño por municipio ya se conocía; solo la separación por relieve era nueva.
- **Un año El Niño promedio** no es el de 2026-27, que no está en los datos.
- **Cambio al código después del preregistro:** solo la lectura del archivo de lluvia, que guarda la serie bajo la clave `precip_mm`. La primera ejecución falló ahí, antes de calcular nada.

## Cómo repetirlo

`python scripts/satelite/en1_nino_relieve.py DIR_CHIRPS DIR_POLIGONOS ONI.txt`

Salida completa en `scripts/satelite/en1_nino_relieve_resultados.json`. ONI de NOAA CPC descargado el 2026-12-23 (SHA-256 `437ecb9a1775e8954a4cb88abbf52d6f436077b0e3799c637228d364768c14e8`). Semilla 20261223.
