# GeoPot: clasificación AASHTO de una arcilla de alta plasticidad

**Caso verificado a mano con la tabla de AASHTO M145.** Es el ejemplo de los textos de mecánica de suelos: pasa el 95 % por el tamiz N.º 200, LL = 60 e IP = 40.

1. Pasa más del 35 % por el N.º 200, así que es material limo-arcilloso (A-4 a A-7).
2. LL = 60 > 40 e IP = 40 > 10, así que es A-7.
3. IP = 40 > LL − 30 = 30, así que es **A-7-6**.
4. IG = (95 − 35)[0,2 + 0,005(60 − 40)] + 0,01(95 − 15)(40 − 10) = 18 + 24 = **42**.

Resultado: **A-7-6 (42)**, con aptitud de subrasante de regular a mala.

Si los finos son 25 % o menos y el IP es 6 o menos, el suelo podría ser A-1 o A-3. En ese caso el endpoint responde 422 y pide el % que pasa el tamiz N.º 40, en vez de suponer el grupo.

## Cómo llamarlo

```bash
python examples/llamar.py examples/geopot-aashto-a-7-6
```

Archivos: [`entrada.json`](entrada.json) y [`salida_esperada.json`](salida_esperada.json).
