# Prerregistro E3 (#642): R_piso en plantas irregulares y núcleos reales

Fijado el 2026-12-09, **antes** de generar estos edificios. El código queda congelado en `teoria_e3_irregular.py`, con sus pruebas en `tests/test_teoria_e3.py`. Lo pidió Wilmer antes de integrar la advertencia en motor-analisis.

## Antecedente y fe de erratas

E1 y E2 se cumplieron (PR #643). Al preparar esta prueba apareció un error en `teoria_e_rigidez.soportes`, que corría un vano la posición de los muros en dos casos de carga en X:

- en el núcleo, con ny impar;
- en el muro central de extremos + centro, con ny par.

**Cómo se trata:**
- El veredicto de E1 y E2 **no cambia**, porque se juzga el código congelado.
- Con la regla corregida, el análisis **exploratorio** sobre el mismo held-out da AUC 0,960 (antes 0,951) y, en el núcleo, AUC 0,985 con sensibilidad 0,80 (antes 0,76).

**La regla corregida (`r_piso_general`)** lee la posición real de los muros paralelos a la carga.
- R* se reajustó con ella sobre los **mismos datos ya vistos** de HE5b2: R* = **0,008451** (a = 9,4474, b = 1,9791).
- Rendimiento en muestra: AUC 0,962, sensibilidad 0,878 y especificidad 0,898.
- Archivo: `teoria_e3_ajuste.json`.

## Edificios nuevos

| Factor | Niveles |
|---|---|
| Sistema | muros; pórtico + muros |
| Forma | rectangular; **en L** (quita el último vano en X de la mitad superior en Y; retroceso en esquina 2P, Tabla A.3-6) |
| Disposición de muros | extremos; núcleo; **núcleo excéntrico** (caja contra el borde x = 0); **asimétrica** (muros solo en los bordes x = 0 y y = 0, torsión 1P) |
| Abertura de losa | no; **sí** (hueco del ascensor dentro del núcleo, o vano de escalera junto al centro; discontinuidad 3P) |
| N | 4, 8 |
| L (m) | 5,0; 6,5 |
| ny | 4, 6 |
| t (m) | 0,08; 0,12 |

Valores fijos: tw = 0,20 m y fe = 0,5. En total son **512 edificios** y 1 024 pares edificio-dirección. Se usa la misma métrica de HE5b2 y la malla 1×1.

En el modelo rígido el nodo maestro va en el centroide de la planta real. En el semirrígido las cargas se reparten por área tributaria real y no hay membrana en el hueco.

**Cómo se aplica R_piso: como lo haría el ingeniero a mano.**
- Toma el rectángulo envolvente de la planta y **no descuenta** ni la L ni el hueco.
- Pone los apoyos en las posiciones de los muros.
- La pregunta es si esa simplificación sigue sirviendo.

## Criterios (los mismos umbrales de E1 y E2)

- **E3.1:** se cumple si se dan las tres condiciones:
  - AUC(ln R_piso) ≥ 0,90;
  - límite inferior del IC95 > 0,85 (bootstrap por edificio, 2 000 réplicas, semilla 578);
  - exactitud balanceada con R* = 0,008451 ≥ 0,80.
- **E3.2:** se cumple si el límite inferior del IC95 de AUC(R_piso) − AUC(cociente A.3.6.7.2 (a) del semirrígido) es mayor que −0,03.

## Qué se hace con cada resultado

| E3.1 | E3.2 | Acción |
|---|---|---|
| Se cumple | Se cumple | La advertencia propuesta (R_piso > R* → recomendar el semirrígido) puede cubrir plantas irregulares, con la regla general. Sigue pendiente de aprobación en un PR aparte. |
| Se cumple | Falla | En plantas irregulares R_piso sirve solo como filtro barato. La advertencia dice "verifique con el modelo semirrígido"; no reemplaza el cociente de la norma. |
| Falla | Cualquiera | La advertencia queda **solo para plantas regulares**. En plantas irregulares, regla de abstención: "R_piso no aplica; use el modelo semirrígido". Se registra como límite. |

Por subgrupo (forma, disposición y abertura) solo se reporta de forma descriptiva; no cambia el veredicto.

## Límites

- Análisis lineal sin torsión accidental.
- Muros de un vano, 3 vanos en X.
- La L y la abertura son de un solo tipo.
- Ningún resultado dice que un edificio sea seguro.
