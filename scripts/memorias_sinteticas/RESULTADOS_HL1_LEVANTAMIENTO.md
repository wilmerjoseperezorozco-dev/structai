# HL1: ¿un índice a mano anticipa el levantamiento en la cimentación?

Preregistro: issue #1398, con el generador publicado el 2026-12-22 antes de correr. Código: `hl1_levantamiento.py`; salida: `hl1_levantamiento_resultados.json`.

**Veredicto: NO CONFIRMADA.** λ = E·h_eq / (W·B/2) ordena bien los edificios, pero no llega al umbral fijado.

| Criterio (200 edificios de evaluación, 39 con tracción) | Exigido | Resultado | ¿Cumple? |
|---|---|---|---|
| AUC de λ | ≥ 0,90 | 0,871 | No |
| Límite inferior del IC 95 % | ≥ 0,85 | 0,813 | No |
| Ventaja sobre Aa·Fa | ≥ 0,03 | 0,099 [0,008; 0,194] | Sí |

Con el corte fijado en la otra mitad (λ* = 0,330): sensibilidad 0,90 y especificidad 0,75. Se le escaparía 1 de cada 10 edificios con tracción.

## Qué se puede decir
- λ no se usa como advertencia en el motor. El levantamiento se sigue calculando con las reacciones 3D.
- La zona sísmica sola informa menos que λ (AUC 0,772).

## Exploratorio, no preregistrado
En los 400 casos, la tracción neta aparece más con Aa = 0,10 (27 de 74) que con Aa = 0,30 (14 de 67). La muestra asigna capacidad mínima (DMI) hasta 0,10 y especial (DES) desde 0,25, y un R menor deja más fuerza de diseño en la base. Sugiere que «zona baja» no significa «sin levantamiento» cuando se diseña con DMI. Hace falta una prueba propia que separe zona y capacidad.

## Límites
- Edificios regulares sintéticos, sin viento, con columnas y vigas por una regla fija: no son diseños revisados.
- λ y la respuesta usan las mismas fuerzas sísmicas. Se mide si la geometría resume el vuelco, no el acierto del motor frente a la realidad.
