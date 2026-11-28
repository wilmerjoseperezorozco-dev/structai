# Viento: succión en el entablado de cubierta (FEMA P-55, Ejemplo 8.7)

**Caso publicado.** Es una vivienda costera con cubierta casi plana (θ ≤ 7°). El viento es de 150 mph (67,06 m/s), la exposición es C, la altura media es 33 ft (10,06 m) y el edificio es cerrado. Se pide la succión sobre una tabla del entablado de 10 ft² (0,929 m²) de área efectiva en las tres zonas de la cubierta.

| Zona | FEMA P-55, Tabla 8-8 (ASD) | Valor nominal esperado (÷ 0,6) |
|---|---:|---:|
| 1 (interior) | 34,7 psf | −2.769 Pa |
| 2 (borde) | 58,2 psf | −4.644 Pa |
| 3 (esquina) | 87,5 psf | −6.983 Pa |

El libro reporta presiones de diseño por esfuerzos admisibles (0,6·W). El endpoint entrega el valor nominal de la NSR-10 B.6.5, así que el valor esperado es el del libro dividido entre 0,6. Los coeficientes GCp de ASCE 7-10 que usa el libro son los mismos de las figuras B.6.5-8 de la NSR-10. La tolerancia es del 1 %. La validación completa, con muros y aleros, está en [`packages/motor-viento/validacion/RESULTADOS_FEMA_P55.md`](../../packages/motor-viento/validacion/RESULTADOS_FEMA_P55.md).

Los muros no están en este ejemplo. El libro los calcula sin la reducción del 10 % que aplica cuando θ ≤ 10°, y un solo llamado al endpoint usa una sola pendiente para todo el edificio.

## Cómo llamarlo

```bash
python examples/llamar.py examples/viento-fema-p55-8-7
```

O con `curl` y `jq`, desde esta carpeta:

```bash
jq -c .cuerpo entrada.json | curl -X POST "$STRUCTAI_API/viento/presiones-componentes" \
  -H "Authorization: Bearer $STRUCTAI_TOKEN" -H "Content-Type: application/json" -d @-
```

Archivos: [`entrada.json`](entrada.json) y [`salida_esperada.json`](salida_esperada.json).
