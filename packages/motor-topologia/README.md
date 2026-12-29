# motor-topologia

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Optimización topológica 2D (SIMP)

Distribución óptima de material en 2D (SIMP modificado con criterio de optimalidad y filtro de sensibilidad o de densidad) para proponer la geometría de modelos puntal-tensor en regiones-D (#1195). F1: optimizador validado contra el benchmark MBB publicado. F2a: verificador puntal-tensor de cerchas planas isostáticas y catálogo (viga alta con carga concentrada o repartida, ménsula, extremo rebajado con colgante, con barras inclinadas o combinado, encepado de 2 pilotes) y verificador 3D para el encepado de 4 pilotes. F2b: extrae la cercha de las densidades (Zhang-Suen, grafo, análisis) y la verifica; si no es isostática, se abstiene.

| Ficha | |
|---|---|
| Estado | **sin endpoint** |
| Normas y métodos | NSR-10 Apéndice C-A (C-A.2.2, C-A.2.5, C-A.3, C-A.4.1, C-A.4.3 y C-A.5); NSR-10 C.12.2 y C.12.5 (anclaje de tensores); NSR-10 C.11.8 y C.15.5.3 (solo en el catálogo) |
| Endpoints | 0 (0 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | no |
| Pruebas del paquete | 64 funciones en 10 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Límites conocidos

- Solo 2D en esfuerzo plano, elástico lineal, espesor constante y una condición de carga (docs/investigacion/TOPOLOGIA_PUNTAL_TENSOR_F0_2026-12.md §7).
- No diseña: las densidades proponen un camino de cargas; los verificadores solo resuelven cerchas isostáticas (planas o espaciales) y el estado es CANDIDATA sin endpoint hasta la F4 (#1195).

### Cómo correr las pruebas

```bash
cd packages/motor-topologia
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->

Optimización topológica 2D por SIMP modificado con criterio de optimalidad. Su fin es **proponer** la geometría de modelos puntal-tensor (NSR-10, Apéndice C-A) en regiones-D, donde `motor-concreto` hoy se abstiene: vigas de gran altura, ménsulas, encepados y aberturas. Épica: #1195. Estado del arte y decisiones: `docs/investigacion/TOPOLOGIA_PUNTAL_TENSOR_F0_2026-12.md`.

**Estado: CANDIDATA, sin endpoint.** Esta es la F1: el optimizador está validado contra el benchmark publicado. No diseña ni verifica la NSR-10; eso llega en la F2 (extracción de la cercha y verificación C-A).

## Validación F1

Media viga MBB (f = 0,5; p = 3; rmin = 0,04·nelx) frente a Andreassen et al. (2011), *Struct. Multidisc. Optim.* 43:1–16, Fig. 3. Criterio preregistrado: error ≤ 1 %.

| Malla | Filtro | Publicado | motor-topologia | Error |
|---|---|---|---|---|
| 60×20 | sensibilidad | 216,81 | 216,81 | +0,002 % |
| 60×20 | densidad | 233,71 | 233,71 | +0,002 % |
| 150×50 | sensibilidad | 219,52 | 219,52 | −0,000 % |
| 150×50 | densidad | 235,73 | 235,73 | +0,002 % |
| 300×100 | sensibilidad | 222,29 | 222,29 (rmin = 12) | −0,002 % |

La Fig. 3 del artículo se reproduce con rmin = 12 en 300×100, es decir 0,04·nelx. El «16» del texto de §3.4 es una errata, la misma que se declaró en la F0. Esa malla queda fuera de la CI por tiempo: unos 73 s solo con el filtro de sensibilidad.

La formulación está reimplementada desde las ecuaciones del artículo, no traducida del código MATLAB. La matriz Q4 se integra por Gauss 2×2 y se prueba su simetría y sus 3 modos rígidos.

## Uso

```python
from src import media_viga_mbb, optimizar
r = optimizar(media_viga_mbb(60, 20, radio_filtro=2.4, filtro="densidad"))
r.cumplimiento, r.iteraciones, r.convergio, r.densidades.shape   # (233.71…, 144, True, (20, 60))
```

Cuando no converge, el resultado lo declara (`convergio = False`) en vez de entregar un diseño como si fuera final.
