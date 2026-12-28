# ¿Vale la pena entrenar aprendizaje por refuerzo para decidir el siguiente sondeo? (#308 D2)

2026-12-27. Medición **exploratoria**, previa a cualquier preregistro. No se entrenó ningún modelo. Todo es sintético.

## Pregunta
Un modelo entrenado solo sirve si le gana al mejor método sencillo. ¿Cuánto más podría ganar, como máximo?

## Método
- Lote de 40 × 30 m, 30 pilotes excavados de 0,5 m con 600 kN, en la arcilla blanda de H1 (Su = 20 + 2z kPa). El largo que pide cada
  punto sale de `motor-pilotes`, con los factores de la NSR-10.
- La resistencia varía dentro del lote como un campo aleatorio. En la mitad de los escenarios puede haber además (probabilidad 50 %)
  un lente blando oculto de 8 m de radio con la mitad de la resistencia.
- Se parte de 4 sondeos y se permiten 2 más, entre 12 posiciones. Pérdida: metros de más, y 19 veces los metros que falten, de modo
  que cada pilote se diseña con el percentil 95.
- Estrategias: azar, máxima duda (varianza de kriging), mejor plan fijo, **golosa** (el sondeo que más baja la pérdida esperada) y
  **óptimo a dos pasos**, que es el techo de cualquier modelo entrenado dentro de este problema.
- 20 escenarios × 40 lotes: COV 15, 30 y 50 %; escala de fluctuación 10, 30 y 80 m, o desconocida.

## Resultado

| Reducción de la pérdida con 2 sondeos más | Sin lente | Con posible lente |
|---|---|---|
| Al azar | 6,4 % | 8,3 % |
| Donde hay más duda | 8,2 % | 9,8 % |
| Mejor plan fijo | 8,4 % | 16,3 % |
| **Golosa** | **8,4 %** | **16,3 %** |
| Óptimo (techo) | 8,4 % | 16,8 % |

La diferencia entre el óptimo y la golosa es, en metros de pilote del lote, de 0,27 % en el peor escenario (media) y de 0,69 % en el
peor de los 800 lotes.

1. **No se entrena.** El techo queda pegado a la regla golosa, que no necesita entrenamiento y se puede explicar.
2. **Lo que importa es qué se mide, no aprender.** Si puede haber una zona blanda, perforar donde el costo es más sensible baja la
   pérdida casi el doble que perforar donde hay más duda.
3. **Decidir sobre la marcha aporta poco.** Sin lente la duda no depende de lo que se va midiendo: es una propiedad conocida del
   kriging. Con lente, el mejor plan fijo iguala a la golosa.
4. **Un sondeo de más se paga pocas veces por ahorro de pilotes.** Con la referencia alta de H7 (0,97 M$ por metro), uno de 30 m no se
   pagó en ningún escenario; uno de 10 m, hasta 2,3 %. Esto **no** autoriza a bajar del mínimo de la NSR-10 (H.3.2.3), ni incluye el
   costo de una falla, de una demora o de un asentamiento.
5. **Usar un solo largo para todo el lote** cuesta de 1 a 7 % más de pérdida, en metros de pilote, que diseñar por zonas; de 6 a 12 %
   si puede haber un lente. Esa mejora no pide más sondeos.

## Lo que mejora en investigaciones anteriores
- **H1 (prueba de carga, #273).** Suponía que un pilote de prueba representa todo el lote. En arcilla, con λ = 1,45:

  | COV de Su dentro del lote | Ahorro en longitud (H1 supone 40 %) | Pilotes con < 80 % de lo que mostró la prueba |
  |---|---|---|
  | 10 % | 35–38 % | 0 % |
  | 20 % | 30–34 % | 0–3 % |
  | 30 % | 23–31 % | 2–10 % |

  El ahorro sigue siendo claro y el veredicto de H1 no cambia, pero la recomendación de `motor-exploracion` ahora lo advierte.
- **H7 (nivel freático, #273).** Aporta el precio de perforar. No se tocó: aquí el nivel es conocido.
- **#308 D2.** Propone «máxima incertidumbre **o** máximo valor de la información». Con zonas blandas posibles debe ser la segunda.
- **#1575.** Misma lección que en los pórticos por piso: medir el margen antes de entrenar.

## Comprobaciones
- Con 3.000 terrenos completos simulados en cada uno de 4 casos, la pérdida real coincide con la prevista (diferencia menor de 2
  errores estándar en los cuatro).
- Con 16 mediciones posibles por sondeo en vez de 8, el margen baja o queda igual: la tabla no lo subestima.
- Con 3 sondeos en vez de 2 (8 lotes, tabla más gruesa), el margen máximo fue 0,37 %.

## Límites
- La estrategia conoce el modelo del suelo (COV, tamaño y probabilidad del lente). En la realidad no se conocen; solo se probó la
  escala de fluctuación desconocida. Un modelo entrenado tendría el mismo problema.
- COV y escalas salen de fuentes secundarias: 15–50 % y 8–80 m ([arXiv 2204.06098](https://arxiv.org/pdf/2204.06098)). No se leyeron
  las tablas de Phoon y Kulhawy (1999) ni de Cami et al. (2020). El COV se aplica al promedio en profundidad, que varía menos.
- Un solo tamaño de lote, tipo de pilote, carga y forma de lente. No cubre taludes, licuación, asentamientos ni varias capas.
- «19 veces» es una convención para diseñar con el percentil 95, no un costo de falla medido.
- El estudio que aplica refuerzo a este problema (*Geodata and AI*, 2025, doi:10.1016/j.geoai.2025.100038) no se pudo leer. **Nada de
  esto dice que sus resultados estén mal.**

## Qué lo haría cambiar
Muchos sondeos por decidir, movilización con costo por distancia, varios equipos a la vez o un subsuelo por capas. Ahí el óptimo ya no
se puede calcular y la golosa puede fallar. Se volvería a medir primero.

Código: `scripts/exploracion/margen_sondeos.py`; resultados: `margen_sondeos_resultados.json`; pruebas:
`packages/motor-pilotes/tests/test_margen_sondeos_308.py`.
