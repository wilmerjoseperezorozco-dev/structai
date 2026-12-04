# Cobertura de numerales NSR-10 por elemento

Generado por `scripts/inventario/cobertura_numerales.py` (#473); no editar a mano. Cada numeral que aplica al elemento tiene un solo estado; los de consecuencia en la seguridad que no están implementados deben estar declarados en los supuestos que ve el usuario o tener un issue abierto.

| Elemento | Numerales | Implementados | Fuera de alcance (declarados) | No aplica | Pendientes | Encabezados |
|---|---|---|---|---|---|---|
| [columna DES/DMO (columna.disenar_columna, endpoint /concreto/columna)](numerales_columna.json) | 103 | 43 | 12 | 34 | 0 | 14 |
| [viga DES (diseno_viga, sismo_viga, endpoint /concreto/viga)](numerales_viga_des.json) | 76 | 17 | 23 | 9 | 0 | 27 |
| [viga DMO (diseno_viga, endpoint /concreto/viga)](numerales_viga_dmo.json) | 67 | 10 | 12 | 23 | 1 | 21 |

## Pendientes: viga DMO (diseno_viga, endpoint /concreto/viga)

- C.21.3.4.7 (pág. 481): soporte lateral de barras (C.7.10.5.3) donde hay confinamiento — #504
