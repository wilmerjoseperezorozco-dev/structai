# Cobertura de numerales NSR-10 por elemento

Generado por `scripts/inventario/cobertura_numerales.py` (#473); no editar a mano. Cada numeral que aplica al elemento tiene un solo estado; los de consecuencia en la seguridad que no están implementados deben estar declarados en los supuestos que ve el usuario o tener un issue abierto.

| Elemento | Numerales | Implementados | Fuera de alcance (declarados) | No aplica | Pendientes | Encabezados |
|---|---|---|---|---|---|---|
| [columna DES/DMO (columna.disenar_columna, endpoint /concreto/columna)](numerales_columna.json) | 103 | 34 | 12 | 34 | 9 | 14 |
| [viga DES (diseno_viga, sismo_viga, endpoint /concreto/viga)](numerales_viga_des.json) | 76 | 17 | 23 | 9 | 0 | 27 |

## Pendientes: columna DES/DMO (columna.disenar_columna, endpoint /concreto/columna)

- C.10.10.2.1 (pág. 382): momento total ≤ 1,4 × primer orden — #485
- C.10.10.7.2 (pág. 384): k ≥ 1 en pórticos con desplazamiento — #485
- C.10.10.7.3 (pág. 384): δs por 1/(1−Q) no mayor que 1,5 — #485
- C.21.3.2 (pág. 480): alcance por axial: Pu ≤ Ag·f'c/10 se diseña como viga — #487
- C.21.3.5.8 (pág. 482): hx ≤ 350 mm en DMO — #486
- C.21.3.5.11 (pág. 482): s fuera de ℓo ≤ 2 × s usada en ℓo — #486
- C.21.3.6.1 (pág. 483): exigencia de columna fuerte–viga débil en DMO — #484
- C.21.3.6.2 (pág. 483): ΣMnc ≥ 1,2ΣMnb en DMO — #484
- C.21.6.1 (pág. 486): alcance DES por axial: Pu ≤ Ag·f'c/10 se diseña como viga — #487
