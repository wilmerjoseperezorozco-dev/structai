# motor-columnas

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Columnas multimaterial (compresión axial)

Resistencia a compresión axial y pandeo por flexión de columnas de acero laminado, tubo relleno de concreto (CFST), madera y guadua, con la carga de Euler como cota elástica explícita (#490 F0).

| Ficha | |
|---|---|
| Estado | **sin endpoint** |
| Normas y métodos | NSR-10 F.2.5; NSR-10 F.2.9.2.2; NSR-10 G.4.3; NSR-10 G.12.9.2 |
| Endpoints | 0 (0 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | no |
| Pruebas del paquete | 19 funciones en 1 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en Cloud Run | sin atestar |

### Límites conocidos

- Solo compresión axial centrada y pandeo por flexión; sin F.2.5.4 ni F.2.5.7 (packages/motor-columnas/README.md)
- Falta validar contra ejemplos publicados de cada familia (#490)

### Cómo correr las pruebas

```bash
cd packages/motor-columnas
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->

Resistencia a compresión axial de columnas de distintos materiales y formas según la NSR-10, con la carga de Euler
como cota elástica explícita. Es la fase F0 de la épica #490 (esbeltez y resistencia óptimas por altura e inercia,
con ML multi-material).

## Qué calcula

| Familia | Base | Numerales | Formas |
|---|---|---|---|
| Acero laminado o tubular sin elementos esbeltos | LRFD, φc = 0,90 | F.2.5.1–F.2.5.3, Tabla F.2.2.4-1a | perfil I de simetría doble, tubo rectangular, tubo circular |
| Tubo de acero relleno de concreto (CFST) | LRFD, φc = 0,75 | F.2.9.1.3, F.2.9.1.4, F.2.9.2.2 | tubo rectangular, tubo circular (compacto, no compacto o esbelto) |
| Madera maciza | ASD (carga admisible) | G.4.3.4–G.4.3.6 | aserrada rectangular, rolliza, laminada |
| Guadua rolliza | ASD (carga admisible) | G.12.9.2 | uno o varios culmos (inercia según G.12.9.2.5) |

Cada resultado (`ResultadoColumna`, salida tipada con `extra=forbid`) trae:
- la capacidad;
- la carga de Euler π²EI/(KL)² con la rigidez de la familia;
- la fracción capacidad/Euler, que siempre es < 1 y lo verifican las pruebas;
- la esbeltez, el régimen, los numerales y los supuestos.

**LRFD y ASD no son comparables sin combinar cargas.** La salida dice cuál es.

## Límites conocidos

- Solo compresión axial centrada y pandeo por flexión, con el mismo K·L en ambos ejes. Sin flexocompresión.
- Acero: no implementa F.2.5.4 (pandeo torsional y flexo-torsional) ni F.2.5.7 (elementos esbeltos). Los rechaza con error, sin asumir.
- CFST: sin barras dentro del tubo; no verifica la transferencia de carga (F.2.9.6).
- Madera y guadua: el ingeniero entrega los esfuerzos admisibles ya modificados (Fc*, E'min, F'c, E0,05). El motor no trae tablas de grupos ni de factores de modificación.
- Guadua: en λ = Ck la norma pasa de la fórmula intermedia (0,60·F'c) a la larga (≈ 0,50·F'c), con un salto. Se aplica tal cual y se avisa en los supuestos.
- Concreto reforzado: está en `motor-concreto` (C.10.10). F1 lo conectará.
- Verificación: cálculos a mano independientes, fronteras entre regímenes, la cota de Euler y el cruce con la curva de `motor-acero-frio`. **Falta validar contra ejemplos publicados de cada familia** (#490).

La capacidad que se entrega es siempre la de la norma. El motor orienta y no autoriza: un optimizador propone; el ingeniero firma.
