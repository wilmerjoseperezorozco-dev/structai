# Curvas de esbeltez óptima λ*(H) — #490 F1

Generado por `validacion/curvas_optimo.py`; no editar a mano. K = 1,0. Materiales de ejemplo (el ingeniero fija los suyos): acero Fy 350 MPa, concreto f'c 28 MPa, madera Fc* 10 MPa y E'min 5000 MPa, guadua F'c 14 MPa y E0,05 7500 MPa.

Cargas de servicio (D, L) en kN: liviana (20.0, 10.0), media (150.0, 75.0), pesada (600.0, 300.0).

Cada celda: λ* / fracción del material aprovechada (capacidad a la altura H ÷ capacidad de la misma sección corta). «—» = ninguna sección de la rejilla resiste. ᵇ = el óptimo es la sección más liviana de la rejilla (λ* refleja el borde de la rejilla, no la mecánica). En acero y CFST no se proponen secciones con KL/r > 200 (F.2.5.2).

## Carga liviana

| Familia / forma | H = 2 m | H = 3 m | H = 4 m | H = 5 m | H = 6 m | H = 8 m | H = 10 m |
|---|---|---|---|---|---|---|---|
| acero_laminado / tubo_circular | 99 / 0.48 ᵇ | 126 / 0.31 | 147 / 0.23 | 162 / 0.19 | 175 / 0.16 | 193 / 0.13 | 192 / 0.13 |
| acero_laminado / tubo_rectangular | 86 / 0.58 ᵇ | 129 / 0.30 ᵇ | 146 / 0.23 | 159 / 0.20 | 169 / 0.17 | 185 / 0.14 | 194 / 0.13 |
| acero_laminado / perfil_i | 79 / 0.63 ᵇ | 119 / 0.35 ᵇ | 159 / 0.20 ᵇ | 198 / 0.13 ᵇ | 152 / 0.21 | 199 / 0.12 | 194 / 0.13 |
| cfst / tubo_circular | 80 / 0.75 ᵇ | 120 / 0.52 ᵇ | 160 / 0.32 ᵇ | 200 / 0.20 ᵇ | 200 / 0.20 | 200 / 0.19 | 200 / 0.18 |
| cfst / tubo_rectangular | 69 / 0.81 ᵇ | 104 / 0.62 ᵇ | 139 / 0.43 ᵇ | 173 / 0.28 ᵇ | 189 / 0.23 | 198 / 0.21 | 192 / 0.21 |
| concreto / rectangular | 27 / 1.00 ᵇ | 40 / 0.54 ᵇ | 53 / 0.30 ᵇ | 67 / 0.19 ᵇ | 80 / 0.14 ᵇ | 89 / 0.11 | 95 / 0.10 |
| madera / rectangular | 25 / 0.54 | 30 / 0.40 | 36 / 0.29 | 42 / 0.22 | 46 / 0.18 | 50 / 0.16 | 48 / 0.17 |
| guadua / culmos | 46 / 0.81 | 56 / 0.67 | 74 / 0.32 | 79 / 0.28 | 81 / 0.27 | 94 / 0.20 | 104 / 0.16 |

## Carga media

| Familia / forma | H = 2 m | H = 3 m | H = 4 m | H = 5 m | H = 6 m | H = 8 m | H = 10 m |
|---|---|---|---|---|---|---|---|
| acero_laminado / tubo_circular | 44 / 0.86 | 62 / 0.75 | 72 / 0.68 | 80 / 0.62 | 102 / 0.46 | 110 / 0.41 | 120 / 0.34 |
| acero_laminado / tubo_rectangular | 50 / 0.83 | 76 / 0.65 | 84 / 0.59 | 97 / 0.50 | 109 / 0.41 | 126 / 0.31 | 141 / 0.25 |
| acero_laminado / perfil_i | 79 / 0.63 ᵇ | 113 / 0.39 | 102 / 0.47 | 124 / 0.32 | 137 / 0.26 | 152 / 0.22 | 150 / 0.22 |
| cfst / tubo_circular | 80 / 0.75 | 120 / 0.52 | 133 / 0.45 | 167 / 0.28 | 171 / 0.28 | 200 / 0.20 | 200 / 0.20 |
| cfst / tubo_rectangular | 69 / 0.81 ᵇ | 104 / 0.63 | 139 / 0.43 | 144 / 0.41 | 160 / 0.33 | 185 / 0.25 | 192 / 0.23 |
| concreto / rectangular | 27 / 1.00 ᵇ | 40 / 0.54 ᵇ | 44 / 0.44 | 56 / 0.28 | 57 / 0.27 | 67 / 0.19 | 74 / 0.16 |
| madera / rectangular | 12 / 0.91 | 17 / 0.81 | 21 / 0.66 | 24 / 0.57 | 27 / 0.47 | 32 / 0.36 | 36 / 0.30 |
| guadua / culmos | 30 / 1.00 | 33 / 0.93 | 42 / 0.86 | 52 / 0.73 | — | — | — |

## Carga pesada

| Familia / forma | H = 2 m | H = 3 m | H = 4 m | H = 5 m | H = 6 m | H = 8 m | H = 10 m |
|---|---|---|---|---|---|---|---|
| acero_laminado / tubo_circular | 22 / 0.96 | 32 / 0.93 | 41 / 0.88 | 48 / 0.84 | 62 / 0.75 | 72 / 0.68 | 82 / 0.61 |
| acero_laminado / tubo_rectangular | 28 / 0.94 | 40 / 0.89 | 50 / 0.83 | 67 / 0.71 | 76 / 0.65 | 88 / 0.56 | 97 / 0.50 |
| acero_laminado / perfil_i | 40 / 0.89 | 58 / 0.78 | 60 / 0.77 | 76 / 0.65 | 90 / 0.55 | 99 / 0.48 | 112 / 0.40 |
| cfst / tubo_circular | 67 / 0.79 | 92 / 0.64 | 94 / 0.67 | 118 / 0.52 | 120 / 0.52 | 133 / 0.45 | 160 / 0.32 |
| cfst / tubo_rectangular | 69 / 0.77 | 94 / 0.62 | 92 / 0.68 | 108 / 0.59 | 122 / 0.51 | 139 / 0.43 | 151 / 0.37 |
| concreto / rectangular | 22 / 1.00 | 29 / 1.00 | 33 / 0.78 | 37 / 0.66 | 44 / 0.46 | 48 / 0.38 | 56 / 0.28 |
| madera / rectangular | 6 / 0.98 | 10 / 0.95 | 12 / 0.91 | 15 / 0.85 | 17 / 0.79 | 21 / 0.66 | — |
| guadua / culmos | — | — | — | — | — | — | — |
