# Cobertura de numerales NSR-10 por elemento

Generado por `scripts/inventario/cobertura_numerales.py` (#473); no editar a mano. Cada numeral que aplica al elemento tiene un solo estado; los de consecuencia en la seguridad que no están implementados deben estar declarados en los supuestos que ve el usuario o tener un issue abierto.

| Elemento | Numerales | Implementados | Fuera de alcance (declarados) | No aplica | Pendientes | Encabezados |
|---|---|---|---|---|---|---|
| [viga DES (diseno_viga, sismo_viga, endpoint /concreto/viga)](numerales_viga_des.json) | 76 | 14 | 23 | 9 | 3 | 27 |

## Pendientes: viga DES (diseno_viga, sismo_viga, endpoint /concreto/viga)

- C.21.1.4.2 (pág. 478): f'c ≥ 21 MPa — #474
- C.21.1.5.5 (pág. 479): fy y fyt de cortante según C.11.4.2 (≤ 420) — #475
- C.21.5.3.3 (pág. 485): soporte lateral de barras (C.7.10.5.3) — #476
