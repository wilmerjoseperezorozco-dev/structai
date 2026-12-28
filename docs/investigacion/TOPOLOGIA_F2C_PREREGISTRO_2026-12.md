# F2c de #1203: preregistro de la validación contra ejemplos publicados

**Fecha de congelación:** 2026-12-17, antes de correr cualquier comparación. Margen del 10 % fijado por Wilmer.
**Estado:** PREREGISTRADO. Este documento no se edita después de ver resultados; las desviaciones van en un anexo fechado.

## 1. Fuentes

| Fuente | Estado | Huella |
|---|---|---|
| Williams, Deschenes y Bayrak (2012), *Strut-and-Tie Model Design Examples for Bridges*, informe TxDOT 5-5253-01-1, CTR, UT Austin | Descargado en `dev\descargas\stm` | SHA-256 `61415e92fb7bd763ee558257240729b4fc128382f7a50bf7c73814b77975c734` |
| FHWA-NHI-17-071 (2017), *Strut-and-Tie Modeling (STM) for Concrete Structures, Design Examples* | **No descargado**: fhwa.dot.gov no conecta desde esta red y ROSA P responde 403 a clientes automáticos. Wilmer lo baja en su navegador | se registra al recibirlo |

Ninguno de los dos PDF entra al repositorio. Se citan con número de página del PDF.

**Lo leído antes de congelar**, declarado para que se sepa qué pudo influir:
- TxDOT, tabla de contenido y resumen de los cinco ejemplos.
- TxDOT, cap. 8 (Ej. 4, zapata sobre 4 caissons), PDF pp. 229–238: geometría, cargas y fuerzas de la Fig. 8.8 del primer caso de carga.
- Nada del Ej. 3b ni de los ejemplos 2D. Nada del FHWA.

## 2. Por qué se comparan fuerzas y no resistencias

Los ejemplos se diseñan con AASHTO LRFD o con la propuesta TxDOT; StructAI verifica por el Apéndice C-A de la NSR-10. Los factores de eficiencia y φ son distintos, así que **no se compara cumple / no cumple** con lo publicado. Lo que no depende de la norma es el equilibrio: con la misma geometría de cercha y las mismas cargas, las fuerzas deben coincidir.

## 3. Validaciones de equilibrio (condición previa, no son la hipótesis)

- **V1, catálogo 2D.** Para cada ejemplo 2D elegible (§4), con la geometría de cercha publicada, las fuerzas de las barras que da `resolver` coinciden con las publicadas con error ≤ 2 % en cada barra con |F| ≥ 5 % de la mayor. El 2 % cubre el redondeo de las cotas publicadas.
- **V2, verificador 3D.** TxDOT Ej. 4, primer caso de carga: con los nodos y cargas de las Figs. 8.8 y 8.9, `resolver_3d` reproduce las fuerzas publicadas con el mismo criterio. Si esa cercha es hiperestática para el verificador (el informe la resuelve con análisis elástico), el resultado es **abstención declarada**, no un fallo del preregistro, y se reporta como límite del motor.

Si V1 falla en un caso, ese caso queda fuera de la hipótesis y se reporta el motivo; no se ajusta la geometría para que coincida.

## 4. Casos elegibles para la hipótesis

Se eligen leyendo **solo** las secciones de geometría y cargas, antes de correr nada:
- ejemplos 2D cuya geometría cubre el catálogo F2a: viga de gran altura simplemente apoyada con carga concentrada o repartida, ménsula, extremo rebajado;
- de FHWA-NHI-17-071, el ejemplo 1 (viga de gran altura simplemente apoyada) cuando esté disponible;
- de TxDOT, los ejemplos cuyo caso coincida con lo anterior. Los que no (marcos, vigas en T invertida con aleros, 3D) quedan fuera y se listan con el motivo.

## 5. Hipótesis H-F2c

> En cada caso elegible, la cercha que extrae la optimización topológica (F2b), cumpliendo C-A, usa **al menos un 10 % menos de acero de tensor** que la cercha del catálogo F2a para el mismo problema.

**Métrica:** acero de tensor Σ T·L/(φ·fy), en cm³, la que ya reporta el motor.

**Igualdad de condiciones:** mismo dominio, cargas, apoyos, espesor, f'c y fy. Los nodos de carga y apoyo de la OT se llevan a los puntos declarados (`mover_a_puntos_declarados=True`), para que la OT no gane solo por acortar la luz, como pasó en la comparación descriptiva del PR #1230.

**Parámetros fijos de la OT** (no se ajustan por caso):
- píxel ≤ h/30, con malla de proporción igual al dominio;
- Vf = 0,3; p = 3; filtro de densidad con rmin = 0,04·nx; 300 iteraciones;
- umbral de binarización 0,5;
- ancho de puntal = el que use el catálogo en ese caso.

**Parámetros del catálogo:** sus valores por defecto, con los anchos de apoyo, placa y tensor del ejemplo publicado cuando los dé.

**Decisión:**
- **PASA** si hay al menos 2 casos evaluables y en todos la reducción es ≥ 10 %.
- **NO PASA** si en algún caso evaluable la reducción es < 10 %.
- Con un solo caso evaluable: se reporta como **indicio**, sin pase.
- **No evaluable** un caso si el catálogo o la OT se abstienen (no isostática, ángulo < 25°, carga lejos del material). Se reporta el motivo y no cuenta a favor ni en contra.

**Predicción propia, declarada antes:** NO PASA. Con los nodos en los puntos declarados, en una viga simplemente apoyada con carga concentrada la OT tiende al mismo arco atirantado del catálogo; la diferencia esperada está en el brazo de palanca, del orden de pocos por ciento.

## 6. Se reporta pero no decide

- Sensibilidad al umbral: 0,3 y 0,7.
- La OT sin mover los nodos (`mover_a_puntos_declarados=False`), para cuantificar cuánto de la diferencia viene de la luz.
- Tiempo de cómputo de la OT.

## 7. Reglas

- Si aparece un error de código durante la corrida, se corrige, se vuelven a correr **todos** los casos y se declara en el anexo.
- No se cambian el margen, los parámetros ni los casos después de ver un resultado.
- El resultado, pase o no pase, se publica en un anexo a este documento y en #1203.

Refs #1203, #1195.
