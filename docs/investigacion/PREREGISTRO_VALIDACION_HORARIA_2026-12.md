# Validación del método horario con respuesta directa (EN25d)

Fecha: 2026-12-27. Ciclo DVT. Issue #1512. Continúa [EN25c](RESULTADOS_CURVAS_HORARIAS.md).

**Exposición previa.** Se conocen todos los resultados de EN25c, incluido el conteo de las 162 (31 de 146), y la edad por el método diario A de
las 149 estaciones de esta prueba. Los datos horarios de esas 149 no se han leído: solo nombres y tamaños.

## Datos

Las **149 estaciones** que el método A evaluó y no entraron en EN25c: 537 MB horarios, descargados con permiso de Wilmer. No se publican
datos ni códigos. El método C queda **congelado** como está en `scripts/hidro/curvas_horarias.py`.

## H4. El método diario marca cambios que no existen

De los años que A dio por «distintos» y que tienen 30 días o más con pares horarios, **más del 20 %** cumple la curva actual hora por hora.
CONFIRMADA si el límite inferior de Wilson supera 20 %; NO_CONFIRMADA si el superior es de 20 % o menos; si no, NO_CONCLUYENTE. Con menos de 30
años revisables, NO_EVALUABLE.

## H5. El método C acierta cuando le faltan horas

Lo directo es ver el caudal publicado y el nivel de la misma hora. Lo que hay que validar es la vía diaria, que se usa donde no hay horas.

1. **Respuesta conocida:** C usando solo horas (sin caudal diario). Entran las estaciones que así dan ANTIGUA o NUEVA.
2. **Prueba a ciegas:** a esas mismas se les esconde todo el caudal horario anterior a los últimos 365 días y C clasifica con la vía diaria.
3. **Pasa si** clasifica 30 o más, con 10 o más antiguas y 10 o más nuevas en la respuesta conocida; acierta en el **90 % o más**; y da por antigua a **no más
   del 5 %** de las nuevas. Con menos estaciones, NO_EVALUABLE. Si no pasa, NO_CONFIRMADA.

H4 se evalúa con el intervalo del 97,5 % y H5 con sus tres condiciones, sin elegir entre ellas.

## Qué pasa con las 162

H3 de EN25c **sigue NO_EVALUABLE** en el registro: su compuerta se fijó y falló. Si H5 pasa, el conteo de las 162 se publica como
**estimación descriptiva**, diciendo que la compuerta cambió después de verlo, junto con el total del país con C en las 371 activas y el peor caso con
las que queden sin evaluar. Si H5 no pasa, no se publica como estimación.

## Qué no prueba

H5 valida la vía diaria en estaciones donde el método A funcionó; en las 162, que son ríos más rápidos, puede fallar más. Por eso se informa
también H5 por separado en las 162 que tengan respuesta conocida, **sin veredicto** porque ya se abrieron. Curva antigua no es «caudal falso».
