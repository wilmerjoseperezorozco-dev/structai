# Anexo 1 al preregistro F2c: corrida solo con TxDOT (2026-12-17)

Preregistro: `TOPOLOGIA_F2C_PREREGISTRO_2026-12.md` (#1235, b203475), sin cambios. Decisión de Wilmer: correr solo
con TxDOT 5-5253-01-1 mientras no esté el PDF de FHWA-NHI-17-071.

## Casos elegibles (§4), decididos leyendo solo las secciones de geometría y cargas

| Ejemplo | PDF p. | ¿Elegible? | Motivo |
|---|---|---|---|
| 1, cabezal de 5 columnas con sesgo | 77 | No | viga continua sobre 5 apoyos, no simplemente apoyada |
| 2, cabezal en voladizo | 125 | No | esquina de marco y voladizo inclinado; el catálogo no lo cubre |
| 3a, T invertida, marco | 155 | No | marco y aleros; el informe la modela en 3D |
| 3b, T invertida, simplemente apoyada | 199 | No | aleros; el informe la modela en 3D |
| 4, zapata sobre 4 caissons | 229 | Solo V2 | 3D |

**H-F2c: NO EVALUABLE con TxDOT** (0 casos 2D elegibles). Ni pasa ni falla; queda abierta hasta el FHWA.
**V1: no aplica** (sin casos 2D).

## V2, verificador 3D (Ej. 4, primer caso de carga, Fig. 8.8, p. 237)

Datos transcritos con página en `packages/motor-topologia/validacion/f2c_txdot_ej4.py`.

**Resultado preregistrado: ABSTENCIÓN.** La cercha publicada tiene 10 nodos (30 ecuaciones) y 16 barras.
Con reacciones verticales en los 4 caissons hay 20 incógnitas, y con las 3 componentes hay 28. `verificar_3d` solo
resuelve sistemas cuadrados, así que se abstiene en los dos casos. Era la salida que el §3 preveía como posible.

**Corrida exploratoria, NO preregistrada:** equilibrio de nudos por mínimos cuadrados con reacciones solo
verticales.
- Rango 20 de 20 y residuo 4·10⁻¹² k. Para esta carga la solución existe y es única, aunque la cercha no resiste una
  carga cualquiera (la malla inferior EFGH no tiene diagonales; se sostiene por la simetría).
- Las 16 fuerzas coinciden con la Fig. 8.8 con error ≤ 0,26 % (peor: IJ −945,9 k frente a −948,4 k). Las reacciones
  coinciden con 1 165,0 y 259,5 k en ±0,4 k.
- El residuo de 0,26 % se explica por el redondeo de las cotas publicadas (1,72; 1,56; 1,58; 0,30 ft).

**Lectura:** la geometría transcrita y el equilibrio son correctos; el límite es del verificador. Mejora candidata,
no hecha aquí: que `resolver_3d` acepte sistemas rectangulares de rango completo y consistentes, en vez de abstenerse,
y que siga abstiéndose si el rango es insuficiente o el residuo no cierra. Si se implementa, la V2 se vuelve a correr
como corrida nueva y declarada, no como reemplazo de esta.

## Pendiente

- PDF de FHWA-NHI-17-071 (Ej. 1, viga de gran altura simplemente apoyada): único caso 2D elegible conocido. Con un
  solo caso, el §5 da como máximo «indicio».
