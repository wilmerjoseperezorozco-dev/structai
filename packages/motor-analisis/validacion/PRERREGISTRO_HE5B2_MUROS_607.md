# Prerregistro HE5b2 (#607): diafragma en sistemas con muros, con métrica normalizada

Fijado el 2026-12-08, **después** de ver los resultados de HE5b ([`RESULTADOS_HE5B_MUROS_607.md`](RESULTADOS_HE5B_MUROS_607.md)) y **antes** de calcular la métrica nueva en cualquier edificio. Se publica como comentario en #607 antes de correr.

## Declaración de sesgo

La métrica nueva se eligió tras ver que la de HE5 divide por valores casi nulos. Eso abre un camino de decisiones dependiente de los datos (*garden of forking paths*). Por eso se toman tres medidas:

1. La malla de búsqueda (ya vista) solo sirve para elegir el dominio.
2. La confirmación descansa en un **held-out nuevo** que no se ha evaluado con ninguna métrica y que es disjunto de la búsqueda y del held-out de HE5b.
3. La prueba cuenta como **una prueba más en la familia de Holm** de la épica #601: m = 29 y umbral 0,05/29 = 0,00172.

## Pregunta

¿Hay un dominio describible de sistemas con muros en el que suponer el diafragma rígido (NSR-10 A.3.6.7.2 b, p. A-47) cambie, en menos de un 5 %, el cortante de los muros (relativo al cortante basal) y la deriva de diseño (relativa a la deriva máxima del edificio)?

## Lo que no cambia respecto de HE5b

- Modelos `muros` y `portico_muros`.
- Muro como columna ancha con brazos rígidos.
- Disposiciones.
- Cargas, E_losa = 0,5·Ec principal, sensibilidades 0,25 y 1,0, ν = 0,2.
- Malla de búsqueda.
- Familia de 135 dominios, regla de elección de dominio, umbral de 5 % y regla de veredicto (Wilson frente a 0,10).

## Métrica nueva

Para cada dirección d:

- **Cortante de muro:** e_V(d) = máx sobre pisos y muros paralelos a d de |V_semi − V_rígido| / V_basal(d), con V_basal = Σ F_i (igual en los dos modelos).
- **Deriva:** e_Δ(d) = máx sobre pisos de |máx_líneas Δ_semi − máx_líneas Δ_rígido| / máx_pisos máx_líneas Δ_rígido, donde Δ es la deriva de piso en todas las líneas verticales.

**Error del edificio** = máx sobre d de {e_V(d), e_Δ(d)}.

Así, un piso con deriva diminuta ya no domina el error. La amplificación real de deriva en las líneas lejos de los muros sigue contando si es grande frente a la deriva máxima del edificio.

**Descriptivos**, que no entran en el veredicto:
- la métrica vieja de HE5b;
- la razón de A.3.6.7.2 (a);
- la fracción de edificios con razón ≤ 2 (rígido permitido por la norma) y error nuevo ≥ 5 %.

## Held-out nuevo

- N ∈ {5, 7, 9} pisos de 3 m.
- L ∈ {4,5; 5,5; 6,5; 7,5} m.
- 3 vanos en X y NY ∈ {4, 5, 6, 7, 8}, es decir, aspecto de 1,33 a 2,67.
- t ∈ {0,07; 0,09; 0,13} m.
- Las 3 disposiciones y los 2 modelos.

En total son 540 edificios por modelo. Ningún valor de N, L ni t coincide con la búsqueda ({3, 6, 10}, {4, 6, 8}, {0,05; 0,10; 0,15}) ni con el held-out de HE5b ({4, 8}, {5, 7}, {0,08; 0,12}).

## Criterios (E_losa principal)

1. **Veredicto global por modelo**, en la malla de búsqueda con aspecto < 3 (486), con la regla de HE5. Lo mismo se reporta en el held-out nuevo completo.
2. **Dominio**, elegido en la búsqueda con la regla de HE5b: n ≥ 30, proporción observada ≤ 5 % y Wilson superior < 0,10. Los empates se resuelven por más disposiciones y luego por mayor aspecto.
3. **Confirmación en el held-out nuevo.** Deben cumplirse todas estas condiciones:
   - n ≥ 30;
   - proporción ≤ 5 %;
   - Wilson superior < 0,10;
   - p binomial exacta de H0: π ≥ 0,10 menor que **0,00172**.

   Nota de potencia: con 0 fallos hacen falta n ≥ 61 (0,9^61 = 0,0016). Con 1 fallo, n ≥ 83.

## Sensibilidad de malla (descriptiva, solo en el held-out nuevo)

- Losa con 2×2 membranas QM6 por vano en el modelo semirrígido.
- En los vanos con muro, el nodo de medio borde es el propio nodo del muro, que así queda unido a la losa en tres puntos.
- Las fuerzas se reparten por área tributaria en la malla fina.
- El modelo rígido no cambia.

Se reportan la proporción y la mediana con las dos mallas. Si el veredicto del held-out cambia con la malla fina, el resultado se declara **sensible a la malla** y la consecuencia no se aplica.

Antes de correr, `tests/test_he5b_muros.py` debe pasar con la malla fina incluida:
- con una losa muy rígida, el semirrígido de malla fina reproduce el rígido (< 1 %);
- la suma de fuerzas nodales es igual a la fuerza del piso.

## Consecuencia

- **Dominio confirmado y no sensible a la malla:** `AB-RVI-HE5-274` se acota a lo que queda fuera del dominio, en ese modelo.
- **En otro caso:** la advertencia y la recomendación de HE5b se quedan.

Ningún resultado dice que el diafragma o el edificio sea seguro. Solo dice si la suposición rígida cambia los cortantes y las derivas lineales menos del umbral.

## Predicción del autor (sesgada, porque ya vio la búsqueda con la métrica vieja)

- `muros`: puede aparecer un dominio con N ≥ 6, t ≥ 0,10 y disposiciones `extremos` o `extremos_centro`. La amplificación de deriva del orden del 10 % lejos de los muros puede seguir superando el 5 % incluso normalizada.
- `portico_muros`: no se espera dominio, por la redistribución muro-pórtico en los pisos altos.

## Limitaciones declaradas

Las mismas de HE5b:
- plantas regulares;
- sin torsión accidental;
- análisis lineal;
- columnas de gravedad continuas.

Además, la malla 2×2 solo da una señal de convergencia. No es un estudio completo.
