# ¿El agua de más en La Mojana viene de la lluvia o del San Jorge? (EN23)

Fecha: 2026-12-24. Ciclo DVT. Pone a prueba el hallazgo exploratorio [EN20](RESULTADOS_MOJANA_SATELITE.md): +3,9 puntos de agua abierta en el interior norte, a igual nivel del Cauca aguas arriba y del Magdalena aguas abajo.

**Exposición previa:** la serie de agua de EN20 ya se conoce. Del San Jorge y de la lluvia solo se ha contado cuántos días hay; no se ha mirado ningún valor ni su relación con el agua.

## Hipótesis

Con la lluvia local y el nivel del San Jorge aguas arriba iguales, el agua abierta del interior norte sigue siendo mayor después de la rotura de 2021.

## Datos

- **Agua:** la misma serie, zona y días de EN20.
- **San Jorge:** nivel de Puerto Córdoba (25027070, latitud 8,07), aguas arriba de La Mojana, media de los 15 días anteriores. Exige 10 días con dato.
- **Lluvia:** CHIRPS v3 mensual, promedio en dos zonas: La Mojana (−75,2 a −74,5; 8,1 a 8,9) y la cuenca del San Jorge (−76,0 a −75,1; 7,3 a 8,4). Acumulado de los dos meses anteriores más la parte transcurrida del mes.
- **Zona de control:** complejo de Ayapel (−75,18 a −74,97; 8,20 a 8,47), alimentado por el San Jorge y aguas arriba de la zona medida. Órbita con más fechas en su período más pobre entre las que lo cubren entero.

## Modelo

Agua = a + Las Flores + Las Flores² + Magangué + San Jorge + San Jorge² + lluvia Mojana + lluvia San Jorge + estación del año (seno y coseno) + d·después. IC95 por remuestreo de meses completos (4.000 veces).

## Reglas

**CONFIRMADA** si se cumplen las tres:
1. d ≥ 2 puntos y su IC95 no incluye el 0.
2. **Rotura falsa:** con una rotura inventada el 2018-01-01 y solo datos anteriores a agosto de 2021, |d falso| es menor que la mitad de d.
3. **Rangos comparables:** al menos el 80 % de los días posteriores caen dentro del rango anterior de cada variable.

Si falla la 1, **NO_CONFIRMADA**. Si pasa la 1 y falla la 2 o la 3, **NO_CONCLUYENTE**.

El cambio en Ayapel se informa y no decide: el San Jorge puede represarse y llevar hasta allá el agua de Caregato.

## Qué no prueba

Aunque se confirme, es una asociación en el tiempo. No mide el caudal del boquete ni descarta otras roturas, obras o cambios de vegetación. Las variables se escogieron antes de verlas; no se añadirán otras para cambiar el veredicto.
