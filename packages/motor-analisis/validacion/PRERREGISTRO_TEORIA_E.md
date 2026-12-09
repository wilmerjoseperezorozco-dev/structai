# Prerregistro: teoría candidata E (rigidez relativa losa–muro)

Fijado el 2026-12-09, **antes** de generar o mirar los edificios del held-out. Código congelado en `teoria_e_rigidez.py`, con pruebas a mano en `tests/test_teoria_e.py`.

## Enunciado

El error de suponer el diafragma rígido en sistemas con muros depende sobre todo de **un número calculable a mano**, `R_piso`. Es el cociente entre la deflexión relativa del diafragma entre pisos y la deriva máxima de los muros:

- **Diafragma:** viga Timoshenko en su plano, con E = fe·Ec, I = t·B³/12 y A_s = 5/6·t·B, apoyada rígidamente en las líneas de muro y con carga uniforme. Se usa c = flecha máxima / carga.
- **Muros:** voladizo de altura N·H con EI = n_muros·Ec·0,70·tw·L³/12 y fuerzas de piso triangulares.
- **Cociente:** `R_piso = máx_i c·|F_i − F_{i−1}| / máx_i deriva_muro_i`.

No requiere el modelo de elementos finitos. El cociente de A.3.6.7.2 (a) de la NSR-10 (p. A-47) sí lo requiere, porque compara deflexiones del modelo semirrígido.

## Lo que ya se vio (declarado)

**Datos usados para construir la teoría.** El parámetro se construyó con los datos de HE5b2 (#607, PR #635): búsqueda y held-out 1×1, con fe = 0,25 / 0,5 / 1,0 y tw = 0,20 m. Son 8 964 pares edificio-dirección.

**Desarrollo** (dos versiones, sin más ajustes):
1. Cociente global k_muros/k_diafragma: AUC en validación cruzada por número de pisos 0,936.
2. Versión por piso `R_piso`: AUC 0,952 en validación cruzada y 0,954 en muestra. Es la que queda congelada.

**Ajuste en la muestra vista** (`teoria_e_ajuste.json`): logística P(error ≥ 5 %) = σ(a + b·ln R_piso), con a = 7,7526 y b = 1,7087.
- **Umbral fijado:** R* = exp(−a/b) = **0,010704**.
- **Rendimiento en muestra:** sensibilidad 0,859, especificidad 0,890 y AUC 0,954, igual a la del cociente de A.3.6.7.2 (a) del modelo de elementos finitos (0,954).

**La versión fuerte ("parámetro único") ya falla en la muestra.** Agregar las covariables (sistema, disposición, N, t, L, ny, dirección y fe) a ln R_piso baja la log-pérdida en validación cruzada de 0,277 a 0,118, y la que más aporta es la dirección de la carga. Por eso la teoría se prueba en su **forma débil: parámetro dominante y suficiente para decidir**, no único. La forma fuerte no se vuelve a probar: se declara refutada en la muestra.

## Held-out nuevo (no generado al fijar esto)

| Variable | Valores |
|---|---|
| N | 4, 8, 12 |
| L (m) | 4,5; 7,0 |
| ny | 3, 5, 8 |
| t (m) | 0,07; 0,12 |
| **tw, espesor de muro (m)** | **0,15; 0,30** (nunca variado antes: siempre fue 0,20) |
| **fe, rigidez de losa / Ec** | **0,35; 0,70** (antes 0,25 / 0,5 / 1,0) |

Se cruzan con los 2 sistemas y las 3 disposiciones: **864 edificios y 1 728 pares edificio-dirección**.

Se usa el mismo modelo, la misma métrica y la misma malla 1×1 de HE5b2. El error de cada par es el máximo entre el error de cortante normalizado y el de deriva normalizada.

## Predicciones y criterios

**E1, el parámetro dominante decide.** Se cumple si se dan las tres condiciones:
- AUC(ln R_piso) para error ≥ 5 % mayor o igual a **0,90**;
- límite inferior del IC95 mayor que **0,85**, con bootstrap por edificio (2 000 réplicas, semilla 578);
- exactitud balanceada con el umbral fijo R* mayor o igual a **0,80**.

**E2, el cálculo a mano no es peor que la norma con el modelo de elementos finitos.** Se cumple si el límite inferior del IC95 de AUC(R_piso) − AUC(cociente A.3.6.7.2 (a) del semirrígido) es mayor que **−0,03** (no inferioridad), con el mismo bootstrap.

## Qué se hace con cada resultado

| E1 | E2 | Lectura | Acción |
|---|---|---|---|
| Se cumple | Se cumple | Teoría E corroborada en su forma débil (no validada) | 1. Registrarla. 2. Proponer, en un PR aparte con su aprobación, una **comprobación previa** en motor-analisis: si R_piso > R*, recomendar el modelo semirrígido. Sería una advertencia, nunca una autorización. 3. Probarla con plantas irregulares antes de generalizar. |
| Se cumple | Falla | R_piso ordena bien, pero el cociente de la norma con el modelo semirrígido es mejor | Se registra como límite. Sirve como filtro barato, no como reemplazo. |
| Falla | Cualquiera | R_piso no generaliza a otros espesores de muro ni rigideces de losa | Teoría E refutada: se registra EN_CONTRA y se publica. |

## Límites

- Plantas rectangulares regulares de 3 vanos en X, análisis lineal, sin torsión accidental. Muros de un vano, columnas de gravedad o pórtico.
- El umbral del 5 % y la métrica son los de HE5b2.
- Ningún resultado dice que un edificio sea seguro.
