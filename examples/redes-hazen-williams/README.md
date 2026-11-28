# Redes: un tanque y un nudo de consumo (Hazen-Williams)

**Caso sintético verificado a mano.** Un tanque con la lámina de agua a 100 m alimenta un nudo a cota 40 m que consume 100 L/s. Lo une una tubería de 1.000 m, 300 mm de diámetro y C = 130. Se piden la pérdida, la carga y la presión en el nudo y la velocidad en el tubo.

| Magnitud | Cálculo a mano | Resultado |
|---|---|---:|
| Pérdida hf | 10,67 × 1000 × 0,1^1,852 / (130^1,852 × 0,3^4,871) | 6,428 m |
| Carga en N | 100 − hf | 93,572 m |
| Presión en N | 93,572 − 40 | 53,572 m.c.a. |
| Velocidad | 0,1 / (π × 0,3² / 4) | 1,415 m/s |

La tolerancia es de 10⁻⁶, porque la red de un solo tramo no necesita iterar. La Resolución 0330 de 2017 fija límites de presión y velocidad. El endpoint devuelve `cumple: null` porque no se le pidió verificarlos.

## Cómo llamarlo

```bash
python examples/llamar.py examples/redes-hazen-williams
```

Archivos: [`entrada.json`](entrada.json) y [`salida_esperada.json`](salida_esperada.json).
