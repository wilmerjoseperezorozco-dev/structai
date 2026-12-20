# motor-fluidos — F1 (#1242)

Núcleo determinista en SI para presión hidrostática, fuerza resultante sobre una placa vertical, continuidad, ecuación de energía entre dos secciones y cantidad de movimiento 1D. Los esquemas rechazan campos adicionales y valores no finitos. Las elevaciones, la presión de entrada y la pérdida de carga de energía se deben indicar explícitamente; el solver no supone pérdidas nulas.

## Dominio de validez de F1

- Líquido de densidad uniforme y flujo estacionario e incompresible.
- La placa es plana y vertical; `segundo_momento_area_centroidal_m4` es el segundo momento respecto al eje horizontal centroidal.
- El resultado de la placa es una fuerza neta: la presión diferencial de superficie es frontal menos posterior, y debe ser no negativa en esta versión.
- La ecuación de energía no incluye bombas ni turbinas. Si la presión absoluta calculada es no positiva, el motor rechaza el caso para revisión de cavitación, separación de columna o datos/modelo.
- Cantidad de movimiento representa un volumen de control 1D con una entrada y salida y velocidades medias uniformes. El usuario declara explícitamente la suma de las fuerzas externas distintas de la pared (por ejemplo, resultantes de presión y peso); de ella se despeja la fuerza de pared. No calcula geometría ni distribución de presión en codos.

F1 no pretende cerrar todos los temas del issue. Quedan para F2: Colebrook/Swamee–Jain, pérdidas locales, Reynolds y medidores con coeficiente y fuente explícitos. F3: Buckingham π, similitud, endpoint y acoplamiento de verificación con `motor-aquai`/`motor-redes`. Hidrostática de superficies curvas, metacentro, aceleración rígida y fluidos no newtonianos siguen fuera de esta primera entrega.

## Ecuaciones de referencia

- `p = p₀ + ρgh`; fuerza de placa `F = (Δp₀ + ρg h̄) A` y `h_CP − h̄ = ρg I_G/F`.
- `Q = A v`; energía `p₁/(ρg)+v₁²/(2g)+z₁ = p₂/(ρg)+v₂²/(2g)+z₂+h_L`.
- Cantidad de movimiento `ΣFₓ = ṁ(V₂−V₁)`, con `ṁ=ρQ`.

Referencias de fundamento: [OpenStax, University Physics 1, §14.1–14.6](https://openstax.org/books/university-physics-volume-1/pages/14-introduction) y [OpenStax §14.6, Bernoulli](https://openstax.org/books/university-physics-volume-1/pages/14-6-bernoullis-equation). Los coeficientes de equipos de F2 deberán citar su fuente específica por tipo y rango.

## Pruebas

`python -m pytest -q packages/motor-fluidos/tests`

