# Topovía: poligonal cerrada cuadrada

**Caso sintético verificado por geometría.** Es una poligonal de cuatro vértices con ángulos interiores de 90° y lados de 100 m. Arranca en N 1000, E 1000 con azimut 0° (hacia el norte). El cierre debe ser perfecto. Las coordenadas se pueden deducir sin calcular nada: el recorrido es antihorario, con los ángulos interiores medidos a la derecha.

| Magnitud | Por qué | Esperado |
|---|---|---:|
| Suma teórica de ángulos | (n − 2) × 180° | 360° |
| Error lineal de cierre | el cuadrado es exacto | 0 m |
| Perímetro | 4 × 100 m | 400 m |
| V1 | 100 m al norte | N 1100, E 1000 |
| V2 | giro al oeste | N 1100, E 900 |
| V3 | de vuelta al sur | N 1000, E 900 |

Sirve para comprobar la convención de ángulos antes de cargar una poligonal real. Las tolerancias de cierre por orden todavía no están cotejadas contra un documento del IGAC; ver los límites en la [ficha del motor](../../packages/motor-topovia/README.md).

## Cómo llamarlo

```bash
python examples/llamar.py examples/topovia-poligonal-cuadrada
```

Archivos: [`entrada.json`](entrada.json) y [`salida_esperada.json`](salida_esperada.json).
