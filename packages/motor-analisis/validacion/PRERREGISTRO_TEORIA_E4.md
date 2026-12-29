# Prerregistro E4 (#642): R_piso en plantas irregulares con al menos dos líneas de muros por dirección

Fijado el 2026-12-09, **antes** de generar estos edificios. El código queda congelado en `teoria_e4_dos_lineas.py`, con sus pruebas en `tests/test_teoria_e4.py`. Lo pidió Wilmer.

## De dónde sale la hipótesis

E3 NO PASÓ en plantas irregulares (AUC 0,571, #644). El fallo se concentró en los muros asimétricos: con una sola línea de muros por dirección, la losa como viga es un mecanismo.

En el exploratorio sin ellos, R_piso dio AUC 0,938. **Ese número salió de mirar los datos de E3, así que no es evidencia.** E4 lo prueba con edificios nuevos.

## Hipótesis

En plantas con retroceso en esquina (2P) o con abertura de losa (3P), y con al menos dos líneas de muros paralelos a cada dirección de carga, R_piso con la regla general sigue distinguiendo los casos donde el diafragma rígido se equivoca en 5 % o más.

R_piso se calcula sobre el rectángulo envolvente, sin descontar la L ni el hueco, y con el mismo R* = 0,008451.

## Edificios nuevos

La malla no repite ningún valor de E3 (lo verifica una prueba).

| Factor | Niveles |
|---|---|
| Sistema | muros; pórtico + muros |
| Forma | rectangular; en L |
| Abertura de losa | no; sí |
| Disposición | extremos; núcleo; núcleo excéntrico; **extremos desplazados** (nueva: muros en Y en x = 0 y x = 2L, muros en X en y = 0 y y = (ny − 1)L) |
| N | 5, 10 |
| L (m) | 5,5; 7,0 |
| ny | 5, 7 |
| t (m) | 0,07; 0,11 |

Valores fijos: fe = 0,5 y tw = 0,20 m. En total son 512 edificios. Se usan el modelo, la métrica y la malla 1×1 de E3 sin cambios.

- **Conjunto principal:** los 384 edificios irregulares, es decir, en L, con abertura o con ambas.
- **Control descriptivo:** los 128 rectangulares sin abertura.

## Criterios (los mismos umbrales de E1, E2 y E3, sobre el conjunto principal)

- **E4.1:** se cumple si se dan las tres condiciones:
  - AUC(ln R_piso) ≥ 0,90;
  - límite inferior del IC95 > 0,85 (bootstrap por edificio, 2 000 réplicas, semilla 578);
  - exactitud balanceada con R* ≥ 0,80.
- **E4.2:** se cumple si el límite inferior del IC95 de AUC(R_piso) − AUC(cociente A.3.6.7.2 (a) del modelo semirrígido) es mayor que −0,03.

## Qué se hace con cada resultado

| E4.1 | E4.2 | Acción |
|---|---|---|
| Se cumple | Se cumple | Propuesta en un PR aparte, con aprobación de Wilmer: el indicador de motor-analisis acepta plantas declaradas 2P o 3P si hay al menos dos líneas de muros por dirección. 1aP y 1bP (torsionales) siguen en abstención, porque aquí no se declaran ni se prueban. |
| Se cumple | Falla | En 2P y 3P, R_piso queda solo como filtro: se informa, pero la abstención del motor no cambia. |
| Falla | Cualquiera | La abstención en toda planta irregular queda como está y se registra como límite. |

Lo que se reporta por disposición, forma y abertura es solo descriptivo y no cambia el veredicto.

## Límites

- Análisis lineal sin torsión accidental.
- 3 vanos en X.
- Un solo tipo de L y de abertura.
- La irregularidad torsional se evalúa solo a través de la geometría, sin el cociente de derivas de la Tabla A.3-6.
- Ningún resultado dice que un edificio sea seguro.
