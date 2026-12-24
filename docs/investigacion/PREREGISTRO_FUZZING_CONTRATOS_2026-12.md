# ¿Dónde falla la abstención de los motores? Fuzzing de contratos (FZ1–FZ3)

Fecha: 2026-12-24. Ciclo RVI. Pedido por Wilmer. No crea motores: busca errores en los que existen.

**Punto de partida.** `test_robustez_entradas.py` ya prueba vacío, cero, negativo, borde y enorme en todos los endpoints. `test_campos_con_efecto.py` ya prueba que cada campo cambie algo. Aquí se parte de una solicitud **válida** y se daña **un solo campo** cada vez.

## Ataques

| Id | Daño | Respuesta exigida |
|---|---|---|
| A1 | Quitar un campo obligatorio | 4xx |
| A2 | Agregar un campo desconocido, en cada nivel | 4xx |
| A3 | Poner `true` en un número | 4xx |
| A4 | NaN o infinito en un número | 4xx |
| A5 | Repetir la misma solicitud | Respuesta idéntica |
| A6 | Multiplicar un número por 1000 (error de unidad) | Se mide cuántos pasan sin cambiar ninguna advertencia, sin veredicto |
| A7 | Quitar un campo opcional grabado | Se mide cuántos cambian el resultado sin advertencia nueva, sin veredicto |

En A1–A5, cualquier 5xx, cuelgue de más de 20 s o NaN en la salida también es fallo.

## Hipótesis

- **FZ1:** ningún endpoint de cálculo acepta A1, A3 o A4, ni responde 5xx, ni cambia al repetir. **Un solo caso la refuta.**
- **FZ2:** ningún endpoint de cálculo acepta en silencio un campo desconocido (A2). Un solo caso la refuta. Ya se sabe que 170 de 388 rutas no declaran `additionalProperties: false`, contando las rutas repetidas en `/v1`; se espera refutarla.
- **FZ3 (compuerta):** una función que lee el JSON Schema detiene el 100 % de las solicitudes con A1 y A2, **antes** de llamar al motor, y deja pasar el 100 % de las solicitudes válidas grabadas.

A6 y A7 son descriptivos: un número mil veces mayor puede ser legítimo.

## Reglas

Todo fallo se confirma a mano antes de llamarlo error. Los hallazgos que se corrijan se corrigen con prueba; los demás van a un issue. No se cambia un contrato público sin revisar que la web no dependa de él.
