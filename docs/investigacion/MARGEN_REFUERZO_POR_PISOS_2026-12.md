# ¿Vale la pena entrenar aprendizaje por refuerzo para las secciones por piso? (#1575)

2026-12-27. Medición **exploratoria**, previa al preregistro. No se entrenó ningún modelo.

## Pregunta
Un método aprendido solo puede ahorrar costo si el optimizador actual deja margen. ¿Cuánto deja, una vez corregido (#1574)?

## Método
24 pórticos sintéticos de 3 a 10 pisos (casos 100 a 123, no usados para corregir el optimizador), con la biblioteca de 48
secciones. El costo del optimizador se compara con el mejor diseño conocido: el mínimo entre tres presupuestos y dos recocidos con
verificación exacta de 40 s cada uno, desde inicios distintos si los hay. Script: `scripts/orquestador/margen_por_pisos.py`.

## Resultado
En 20 de los 24 se halló diseño. Exceso de costo sobre el mejor conocido:

| Presupuesto (unidades) | Con diseño | Media | Mediana | Máximo |
|---|---|---|---|---|
| 900 | 19 de 20 | 10,2 % | 6,0 % | 34,9 % |
| 1200 | 19 de 20 | 1,9 % | 0,0 % | 17,0 % |
| **2000 (producción)** | **20 de 20** | **0,11 %** (IC95 0,02–0,22) | 0,0 % | 0,76 % |

Con 2000 unidades, en 15 de 20 no se halló nada más barato.

## Decisión
**No se entrena para ahorrar costo.** Aun un método que siempre hallara el mejor diseño conocido ganaría 0,11 % en promedio, menos
que la incertidumbre de cualquier precio del presupuesto. Los tres pórticos donde el piloto dejaba ver hasta 18 % de margen lo
debían a un error del optimizador, no a la falta de aprendizaje.

Queda margen de **tiempo**: el optimizador tarda de 5 a 29 s con 12 procesos a la vez (mediana 17 s). Para eso el candidato natural
es un modelo supervisado que proponga secciones y el motor que verifique (#1204), no el refuerzo. Antes conviene probar lo que no
necesita modelo: la biblioteca de uniformes gasta 720 de las 2000 unidades.

## Límites
- «Mejor conocido» no es óptimo demostrado: el margen real puede ser mayor. El respaldo es que en 12 pórticos pequeños el
  optimizador coincide con la enumeración exacta (#1574).
- Los recocidos parten de diseños del propio optimizador, así que no son del todo independientes.
- Son pórticos sintéticos y regulares, con una sola biblioteca. No cubre edificios 3D ni irregulares.
- En los 4 sin diseño no se demostró que no exista.

## Regla que queda
Antes de entrenar un optimizador aprendido se mide el margen frente al mejor método sencillo ya corregido. Si no alcanza para
importar, no se entrena.
