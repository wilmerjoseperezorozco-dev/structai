# ¿Tiembla más en 2026? Preregistro SM1–SM6

Fecha: 2026-12-24. Issue #1525. Pregunta de Wilmer Pérez. Sigue el [protocolo de Graduación](../hipotesis/PROTOCOLO_GRADUACION.md). Este archivo se guarda con commit antes de descargar el catálogo de eventos.

## Lo que ya se había visto

Solo los conteos anuales mundiales de 2016 a 2026 con M ≥ 5, 6, 7 y 8, y dos eventos sueltos (Chiapas, 30 de noviembre, Mw 6,8, a 127 km; Van, 19 de diciembre, Mw 5,8). También el ONI de 2026. SM1 no es, por tanto, del todo ciega; las otras cinco sí.

## Datos

- **Sismos:** catálogo ComCat del USGS, `eventtype=earthquake`, M ≥ 5,5, 1976-01-01 a 2026-12-24 (UTC). Son 24.021 eventos.
- **El Niño:** ONI de la NOAA (CPC). Cada trimestre móvil se asigna a su mes central.
- **Placas:** límites de Bird (2003), en la versión que publica Esri como servicio.
- **Réplicas:** se retiran con las ventanas de Gardner y Knopoff (1974), de mayor a menor magnitud. Es la única separación; no se prueban otras y se elige la mejor.

## Hipótesis

| Id | Enunciado | Se confirma si | Predicción |
|---|---|---|---|
| **SM1** | 2026 tiene más sismos fuertes que lo normal | Con M ≥ 7 **o** con M ≥ 6,5, el conteo supera el percentil 97,5 predictivo de 1976–2025 (binomial negativa por momentos, ajustada a los días transcurridos) | No |
| **SM2** | Los sismos M ≥ 7 sin réplicas (1976–2025) no ocurren al azar en el tiempo: hay ciclos o rachas | p < 0,05 (Holm) en la prueba de tiempos de espera frente a una exponencial, con p por simulación | No |
| **SM3** | Los sismos de 2026 están en los bordes de placa | ≥ 85 % de los M ≥ 5,5 a menos de 200 km de un límite **y** al menos 3 veces la fracción de la Tierra que ocupa esa franja | Sí |
| **SM4** | El Niño cambia el ritmo mundial de sismos | Entre meses con ONI ≥ 0,5 y meses con \|ONI\| < 0,5, el ritmo M ≥ 5,5 sin réplicas difiere ≥ 5 % **y** p < 0,05 (Holm) con desplazamientos circulares de la serie | No |
| **SM5** | El mapa de sismos pasados anticipa **dónde** ocurren los de 2026 | El 10 % de la superficie con más actividad suavizada de 1976–2025 contiene ≥ 80 % de los M ≥ 6 de 2026 **y** supera a la franja de igual área más cercana a los bordes de placa | Sí |
| **SM6** | Un sismo muy grande dispara otros lejos | Tras M ≥ 7,5 (1976–2025), el ritmo M ≥ 5,5 a más de 1.500 km en los 3 días siguientes supera ≥ 10 % al de los 30 días previos **y** p < 0,05 (Holm), por permutación de signos entre sismos | No |

## Reglas

- Holm sobre SM2, SM4 y SM6. SM1, SM3 y SM5 se juzgan por su criterio.
- SM4 informa el efecto mínimo que habría podido ver. Si es mayor que 5 %, el veredicto es NO_EVALUABLE.
- SM5 se repite sin cambiar nada para cada año de 2006 a 2025, entrenando solo con años anteriores. Es una comprobación de estabilidad, no otro intento.
- Suavizado de SM5: núcleo gaussiano de 75 km sobre celdas de área casi igual de ~100 km de lado, más un fondo uniforme del 1 %. No se ajusta.
- Los rezagos de 1 a 12 meses con el ONI y el ritmo por países son exploratorios y no cambian veredictos.

## Lo que esta prueba no puede decir

- No predice la fecha, el lugar exacto ni la magnitud de ningún sismo. Ningún resultado se comunicará así.
- M ≥ 5,5 no cubre los sismos pequeños que siente una región, ni el daño: el daño depende de la profundidad, la distancia, el suelo y las construcciones.
- La NSR-10 se aplica igual, cualquiera que sea el resultado.
