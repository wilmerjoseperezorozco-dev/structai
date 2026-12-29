# Prerregistro HE5b (#607): diafragma rígido frente a semirrígido en sistemas con muros

Fijado el 2026-12-08, **antes** de comparar el modelo rígido con el semirrígido en cualquier edificio con muros. Código: `he5b_muros_607.py`. Épica #601; regla de origen `RVI-HE5-274` (abstención `AB-RVI-HE5-274`).

## Pregunta

HE5 (#274) midió la equivalencia del diafragma rígido solo en pórticos sin muros: 2 de 162 edificios dieron un error ≥ 5 %. ¿Hay un dominio describible de sistemas con muros en el que suponer el diafragma rígido (NSR-10 A.3.6.7.2 b, p. A-47) cambie los cortantes de muro y las derivas menos de un 5 %?

## Modelos elásticos (NSR-10 A.3.2.1, p. A-41)

| Modelo | Qué representa | Cómo se modela |
|---|---|---|
| `muros` | Muros de carga (A.3.2.1.1) y combinado (a) (A.3.2.1.2 a) | Muros con columnas de gravedad, sin vigas a momento |
| `portico_muros` | Combinado (b) (A.3.2.1.2 b) y dual (A.3.2.1.4) | Pórtico resistente a momentos (vigas y columnas de HE5) con muros |

El combinado (b) y el dual comparten un modelo elástico. El requisito dual de que el pórtico resista el 25 % por sí solo (A.3.2.1.4 c) es de diseño del pórtico, no de rigidez. Por eso el issue habla de "≥ 150 casos por sistema", pero aquí se cuentan **dos modelos**, cada uno con 486 edificios de aspecto < 3.

**Muro:**
- Columna ancha en el punto medio del vano, con brazos rígidos (10 × A e I del muro) a los dos nodos del vano en cada piso.
- Espesor 0,20 m y longitud igual a la luz.
- Inercia 0,70·Ig (C.10.10.4.1 a).
- Se quita la viga del vano que ocupa el muro.

**Validación del muro**, en `tests/test_he5b_muros.py`:
- la columna ancha reproduce PH³/3EI dentro del 1 %;
- con una losa muy rígida, el semirrígido reproduce el rígido.

**Disposiciones de muros:**
- `extremos`: muros en X en los dos bordes cortos y muros en Y a media longitud en los bordes largos.
- `nucleo`: caja en el vano central.
- `extremos_centro`: `extremos` más un muro en X en el eje central.

**Losa, cargas y medida de los modelos:** igual que HE5.
- Una membrana QM6 por vano.
- E_losa = 0,5·Ec principal, con sensibilidad 0,25·Ec y 1,0·Ec, ν = 0,2.
- Fuerza horizontal equivalente A.4.3 con T = Cu·Ta (Ta de muros), Aa = 0,25 y perfil D.
  - Rígido: la fuerza va en el centro de masa.
  - Semirrígido: la fuerza se reparte en los nodos por área tributaria.
- Direcciones X e Y por separado.

**Sensibilidad adicional:** inercia del muro corregida por deformación de cortante, como un voladizo de altura total. Sin esa corrección el muro queda más rígido y el error sale por exceso.

## Mallas

- **Búsqueda:**
  - N ∈ {3, 6, 10} pisos de 3 m;
  - L ∈ {4, 6, 8} m;
  - 3 vanos en X y NY ∈ {3, …, 9}, es decir, aspecto de 1 a 3 (el aspecto 3 solo es descriptivo);
  - t ∈ {0,05; 0,10; 0,15} m;
  - las 3 disposiciones y los 2 modelos.
- **Held-out:** valores intermedios que no están en la búsqueda: N ∈ {4, 8}, L ∈ {5, 7} m, NY ∈ {4, 5, 7}, t ∈ {0,08; 0,12} m, con las 3 disposiciones y los 2 modelos.

## Medida

**Error de un edificio:** el máximo, entre direcciones, de dos errores:

- **Cortante de muro.** En cada piso se calcula máx_muro |V_semi − V_rígido| / máx_muro |V_rígido|, solo con los muros paralelos a la carga, y se toma el peor piso.
- **Deriva.** En cada piso se calcula |máx deriva_semi − máx deriva_rígido| / máx deriva_rígido, sobre todas las líneas verticales (columnas y muros), y se toma el peor piso.

**Descriptivo:** la razón de A.3.6.7.2 (a) por piso, máxima deflexión del diafragma / promedio de deflexiones. Se cuenta como "flexible" si supera 2.

## Criterios (E_losa principal)

**1. Veredicto global por modelo**, con aspecto < 3 (486 edificios). Usa la misma regla de HE5 sobre la proporción con error ≥ 5 % y su IC95 de Wilson:

| Veredicto | Condición |
|---|---|
| CONFIRMADA | límite superior < 0,10 |
| REFUTADA | límite inferior > 0,10 |
| NO CONCLUYENTE | en otro caso |

**2. Dominio.** La familia de candidatos se fija aquí: 135 dominios de la forma aspecto ≤ a, t ≥ t0, N ≤ n0 y disposición ∈ S, con:
- a ∈ {1, 2, 8/3};
- t0 ∈ {0,05; 0,10; 0,15};
- n0 ∈ {3, 6, 10};
- S ∈ {todas, extremos, núcleo, extremos_centro, extremos o extremos_centro}.

En la malla de búsqueda se elige, por modelo, el candidato con más edificios (n ≥ 30) que tenga proporción observada ≤ 5 % y límite superior de Wilson < 0,10. Los empates se resuelven por más disposiciones y luego por mayor aspecto.

**3. Confirmación del dominio en el held-out.** El dominio queda confirmado si se cumplen todas estas condiciones:
- n ≥ 30;
- proporción ≤ 5 %;
- límite superior de Wilson < 0,10;
- p binomial exacta de H0: π ≥ 0,10 menor que 0,05/28 = 0,0018 (umbral de Holm de la épica #601 para la primera prueba).

## Consecuencia

- **Dominio confirmado:** la advertencia `AB-RVI-HE5-274` se acota a lo que queda fuera del dominio, en ese modelo.
- **Dominio no confirmado:** la advertencia sigue igual para ese modelo.
- **Veredicto REFUTADO:** se agrega una recomendación de usar el semirrígido.

Ningún resultado se interpreta como "el diafragma es seguro". Solo dice si la suposición rígida cambia los cortantes y las derivas lineales menos del umbral.

## Limitaciones declaradas

- Plantas rectangulares y regulares, sin aberturas, entrantes ni retrocesos (irregularidades 2P y 3P fuera del alcance).
- Muros de una sola luz y espesor fijo. Euler-Bernoulli sin deformación por cortante en el principal (se reporta la sensibilidad).
- Malla de losa de una membrana por vano, sin estudio de convergencia, igual que HE5.
- Sin torsión accidental. Ambos modelos reciben la misma resultante en el centro de masa.
- El modelo `muros` conserva las columnas de gravedad empotradas en la base y continuas, que aportan algo de rigidez lateral.
