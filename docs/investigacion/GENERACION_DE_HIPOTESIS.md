# Cómo generar hipótesis nuevas para StructAI

Complementa el [protocolo de Graduación](../hipotesis/PROTOCOLO_GRADUACION.md), que empieza cuando la hipótesis ya existe. Aquí se define de dónde sale y cómo se filtra. No cambia ningún umbral vigente.

## 1. Embudo

| Paso | Qué se hace | Se descarta si |
|---|---|---|
| 1. Decisión | Escribir qué decisión de obra cambiaría | Ninguna |
| 2. Física | Escribir la identidad, las unidades y el signo esperado | No hay mecanismo; queda como descripción |
| 3. Línea base | Elegir la regla más simple que ya funciona | La idea no puede superarla ni en teoría |
| 4. Datos | Buscar en la copia local, luego en fuentes abiertas | No hay forma de reservar datos |
| 5. Tamiz | Explorar **solo la mitad**, por grupos completos | No pasa Benjamini-Hochberg o el efecto es menor que el mínimo |
| 6. Contraste | Repetir en la otra mitad y descontar el factor obvio | Cambia de signo o desaparece |
| 7. Preregistro | Congelar criterio, tamaño y regla de abstención | No alcanza la potencia |
| 8. Prueba | Datos nuevos: otro lugar, otro año o una fuente independiente | — |
| 9. Destino | Motor, límite, abstención o archivo | — |

Los pasos 1 a 6 solo dan **EXPLORATORIA**. Confirmar exige el paso 8.

## 2. Orden de prioridad

Cada idea recibe de 0 a 3 en: decisión que cambia, datos disponibles, facilidad de refutarla y costo de equivocarse. Se empieza por la mayor suma. Con un 0 en datos o en refutación, la idea espera.

## 3. Cuatro caminos

1. **Residuos de un motor.** Calcular con la física y estudiar lo que no explica. Es el camino preferido: el aprendizaje corrige, no reemplaza.
2. **Desacuerdo entre fuentes.** Dos tablas o normas que no coinciden señalan una variable que falta.
3. **Regresión simbólica.** Solo con variables adimensionales o unidades coherentes, y pocas constantes. Una fórmula corta se revisa a mano.
4. **Datos sintéticos.** Buscan casos donde el motor se rompe o dos métodos se contradicen. Nunca confirman.

## 4. Ejemplo: tamiz municipal

[`RESULTADOS_TAMIZ_MUNICIPAL_2026-12-23.md`](RESULTADOS_TAMIZ_MUNICIPAL_2026-12-23.md): 60 pares probados, 19 pasan el tamiz, 18 se repiten en departamentos no vistos y solo 6 conservan un efecto al descontar la pendiente. El paso 6 evitó presentar otras 8 asociaciones que eran, sobre todo, la montaña.

## 5. Errores que ya nos costaron

- Validar al azar en vez de por lugar completo infla el resultado.
- Un conteo de emergencias mide también quién reporta.
- Los precios de INVIAS comparten insumos: su correlación es en parte por construcción.
- Un resultado negativo también se registra.
