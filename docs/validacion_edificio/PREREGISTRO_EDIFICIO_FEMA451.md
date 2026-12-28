# Prerregistro: un edificio completo publicado contra el motor de edificio 3D

Fecha: 2026-12-27. Escrito **antes** de ejecutar el motor sobre este edificio.

## Fuente

FEMA 451, *NEHRP Recommended Provisions: Design Examples*, capítulo 6 (F. A. Charney): edificio de concreto reforzado de
12 pisos y sótano, analizado por el autor en ETABS. Se usa la versión de Honolulu (solo pórticos) y, para el detallado
especial, los elementos del Marco 1 de Berkeley. El documento no se versiona; aquí solo hay datos numéricos citados.

La fuente usa NEHRP 2000 y ACI 318-99. Una diferencia que venga de la norma no es un defecto del motor.

## Lo que ya se sabía antes de calcular

Al leer el código para escribir estas reglas aparecieron dos sospechas. Se declaran porque no son hallazgos ciegos:

- **S1.** `construir_modelo` reparte siempre la losa por líneas a 45° (dos direcciones). El edificio publicado, como las placas
  aligeradas, lleva la carga en **una** dirección. La viga principal quedaría subcargada. Predicción por área aferente:
  33 % de la carga publicada en la viga de 20 ft del Marco 1 y 62,5 % en la viga interior de 40 ft.
- **S2.** La carga triangular o trapezoidal se cambia por una uniforme de igual **total**, no de igual momento. Predicción: en un
  panel cuadrado el momento de empotramiento de la losa queda 20 % por debajo del exacto (1/12 contra 5/48) y el del centro de una viga
  simplemente apoyada 25 % por debajo (1/8 contra 1/6).

## Etapas, dato publicado y tolerancia

| Etapa | Qué se compara | Tolerancia |
|---|---|---|
| E1 | Ta y límite Cu·Ta; factor k y fuerzas Fx con el V, los pesos y T publicados | 2 %; Fx 1 % |
| E2 | Periodo N-S, inercia bruta, 1,78 s | 5 % |
| E3 | Derivas N-S de los 12 pisos con las fuerzas publicadas × 0,808 y 0,5·Ig | 10 % por piso |
| E4 | Índice de estabilidad con las derivas, cargas y cortantes publicados | 2 % |
| E5 | Carga muerta y viva por metro en la viga del Marco 1 (2,14 y 0,66 kip/ft) y en la interior (3,38 y 0,90) | 5 % |
| E6 | Mn y Mpr de las vigas; cortante por capacidad | 2 % |
| E7 | Columna 30×30 in con 12 #8: Mn ≥ 8095 kip·in con Pu = 275 y 861 kip; Ash y separación | 3 % |
| E8 | Fuerza cortante del nudo, 560,5 kip | 2 % |
| E9 | Factor k de longitud efectiva con Ψ = 0,39: 1,15 (leído en nomograma) | 5 % |

Para E2 y E3 el motor no se usa con su idealización por defecto, sino que se arma con `Portico3D` un **modelo equivalente** al de
la fuente: vigas T (C.8.12), zonas rígidas del 50 % en los nudos, sótano de 15 ft con el primer piso arriostrado y masas publicadas.
Aparte se informa el resultado de la idealización por defecto (ejes, vigas rectangulares), sin tolerancia.

## Diferencias conocidas

- El Ec del concreto liviano no está en la fuente. Se supone 33·wc^1,5·√f'c con wc = 115 lb/ft³ y se informa 110 y 120.
- Las vigas de los vanos extremos de los Marcos B y C son más bajas y la fuente no da su altura; se usa la altura completa.
- La fuente resta 0,85 o 0,75 a la resistencia del concreto liviano; el motor es para peso normal. Las resistencias a cortante
  del concreto no se comparan.
- Los φ difieren (0,80 contra 0,90 en flexión): se compara Mn, no φMn.
- La dirección E-W no se compara: los Marcos 1 y 8 tienen dos columnas más y las vigas interiores son acarteladas.
- Las cuantías totales no se comparan: la fuente no las publica.

## Reglas

1. No se cambia ninguna tolerancia ni supuesto después de ver un resultado. Si hace falta otro cálculo, se rotula exploratorio.
2. Toda etapa que no pase se clasifica como defecto del motor, diferencia de norma, diferencia de modelo o error de la fuente, con
   una cuenta independiente que lo demuestre.
3. Se corrigen los defectos; no se ajusta nada para acercarse a la fuente.
4. Se publican todas las etapas, pasen o no.
5. Un edificio no valida el motor entero. Lo que esta comparación no toca (viento, torsión, E-W, muros) se dice.
