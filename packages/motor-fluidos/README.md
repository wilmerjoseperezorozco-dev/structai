# motor-fluidos — F1 (#1242)

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Mecánica de fluidos (hidrostática, energía, tuberías, medidores y similitud)

Fundamento de fluidos (#1242 F1): presión absoluta y manométrica en un líquido en reposo, fuerza y centro de presión sobre una compuerta rectangular vertical, presión aguas abajo por la ecuación de energía con pérdida declarada y continuidad, y fuerza de pared por cantidad de movimiento 1D; cada respuesta trae su verificación por otro camino (integral de Gauss–Legendre, cargas sumadas término a término o flujos de entrada y salida). Hidrostática completa (#1242 F1): manómetros de varios fluidos (verificados por el recorrido inverso), fuerza y centro de presión sobre placas inclinadas rectangulares, circulares y triangulares (verificados por integración por franjas), compuertas de arco circular (proyecciones en forma cerrada contra la integral de la presión), flotación y metacentro de cajones (GM contra el brazo adrizante exacto a 1°), aceleración lineal y rotación de tanques (con conservación del volumen) fuerza de anclaje de codos y reducciones en 2D (verificada en ejes girados) y fuerza y potencia de chorros libres sobre placas y álabes fijos o móviles (verificada por energía en ejes fijos). Tuberías y medidores (#1242 F2): pérdida, caudal o diámetro por Darcy-Weisbach con flujo laminar o Colebrook-White (verificado con la solución cerrada por la omega de Wright o con el perfil de Poiseuille) y pérdidas menores, comparado con Hazen-Williams; Venturi, boquilla, placa de orificio, orificio de pared, vertederos rectangular, triangular y Cipolletti, y compuerta de fondo con fuerza y chequeo de ahogamiento. Propiedades del agua por temperatura con las formulaciones de IAPWS, grupos adimensionales por el teorema π (exponentes exactos) y escalas modelo–prototipo por Froude o Reynolds (#1242 F3).

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | Mecánica de fluidos elemental: p = p₀ + ρgh, F = (Δp₀ + ρgh̄)A, y_CP = h̄ + ρgI_G/F, Q = Av, ecuación de energía con h_L, ΣF = ṁ(V₂ − V₁); IAPWS SR6-08(2011), SR1-86(1992) y R1-76(2014); Teorema π de Buckingham; similitud de Froude y Reynolds; Darcy-Weisbach, Colebrook-White, Swamee-Jain, Hazen-Williams; Torricelli, Francis y Cipolletti; Arquímedes y metacentro (GM = KB + BM − KG), equilibrio relativo en tanques acelerados |
| Endpoints | 19 (19 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 37 funciones en 5 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/fluidos/aceleracion` | SolicitudAceleracion | ResultadoAceleracionMotor | Superficie libre y presión en un tanque con aceleración lineal o rotación, conservando el volumen |
| POST | `/fluidos/agua` | SolicitudAgua | ResultadoAguaMotor | Densidad, viscosidad, tensión superficial y presión de vapor del agua por temperatura (IAPWS) |
| POST | `/fluidos/buckingham` | SolicitudBuckingham | ResultadoBuckinghamMotor | Grupos adimensionales por el teorema π, verificados con un cambio de unidades |
| POST | `/fluidos/chorro` | SolicitudChorro | ResultadoChorroMotor | Fuerza y potencia de un chorro libre sobre una placa o un álabe, fijos o móviles, verificadas por energía |
| POST | `/fluidos/codo` | SolicitudCodo | ResultadoCodoMotor | Fuerza de anclaje de un codo o reducción por cantidad de movimiento 2D, verificada en ejes girados |
| POST | `/fluidos/compuerta` | FuerzaHidrostatica | ResultadoCompuertaMotor | Fuerza hidrostática y centro de presión sobre una compuerta rectangular vertical |
| POST | `/fluidos/compuerta-fondo` | SolicitudCompuertaFondo | ResultadoCompuertaFondoMotor | Caudal y fuerza en una compuerta de fondo con descarga libre, con chequeo de ahogamiento |
| POST | `/fluidos/energia` | SolicitudEnergia | ResultadoEnergiaMotor | Presión aguas abajo por la ecuación de energía con pérdida declarada y continuidad |
| POST | `/fluidos/flotacion` | SolicitudFlotacion | ResultadoFlotacionMotor | Calado, metacentro y estabilidad inicial de un cajón flotante, verificados con el brazo adrizante exacto |
| POST | `/fluidos/manometro` | SolicitudManometro | ResultadoManometroMotor | Presión al final de un manómetro de varios fluidos, verificada por el recorrido inverso |
| POST | `/fluidos/medidor-presion` | SolicitudMedidorPresion | ResultadoMedidorPresionMotor | Caudal de un Venturi, boquilla o placa de orificio con el coeficiente declarado, verificado por energía |
| POST | `/fluidos/momento` | SolicitudMomento | ResultadoMomentoMotor | Fuerza de la pared sobre el fluido por cantidad de movimiento 1D |
| POST | `/fluidos/orificio` | SolicitudOrificio | ResultadoOrificioMotor | Caudal por un orificio de pared libre o sumergido, comparado con la integral de la velocidad |
| POST | `/fluidos/plano-inclinado` | SolicitudPlanoInclinado | ResultadoPlanoInclinadoMotor | Fuerza y centro de presión sobre una placa inclinada (rectángulo, círculo o triángulo), verificados por integración |
| POST | `/fluidos/presion` | EstadoHidrostatico | ResultadoPresionMotor | Presión absoluta y manométrica a una profundidad en un líquido en reposo |
| POST | `/fluidos/similitud` | SolicitudSimilitud | ResultadoSimilitudMotor | Escalas modelo–prototipo por Froude o Reynolds, con los dos números en ambos |
| POST | `/fluidos/superficie-curva` | SolicitudSuperficieCurva | ResultadoSuperficieCurvaMotor | Fuerza sobre una compuerta de arco circular, con proyecciones verificadas por integración de la presión |
| POST | `/fluidos/tuberia` | SolicitudTuberia | ResultadoTuberiaMotor | Pérdida, caudal o diámetro de una tubería por Darcy-Weisbach (laminar o Colebrook) con pérdidas menores, comparado con Hazen-Williams |
| POST | `/fluidos/vertedero` | SolicitudVertedero | ResultadoVertederoMotor | Caudal de un vertedero rectangular, triangular o Cipolletti, verificado por integración |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Líquido de densidad uniforme, estacionario e incompresible; placas planas rectangulares, circulares o triangulares y arcos circulares; flotación solo de cajones prismáticos con KG declarado y estabilidad inicial; sin bombas ni turbinas.
- Aceleración rígida sin descubrir el fondo; el codo usa velocidades uniformes (β = 1); el chorro, un álabe de una sola salida y movimiento en la dirección del chorro. Las propiedades por temperatura son solo de agua pura entre 0,01 y 99 °C a presión atmosférica; de otro líquido, ρ y μ se declaran con su fuente. Similitud sin distorsión vertical; el teorema π no dice si falta una variable.
- En energía y momento, las pérdidas y las fuerzas distintas de la pared las declara el usuario; en tuberías se declaran ε y K, y en medidores el coeficiente, siempre con su fuente. Solo fluidos newtonianos; en transición (Re 2000–4000) usa Colebrook con advertencia. Vertedero y compuerta solo con descarga libre.

### Cómo correr las pruebas

```bash
cd packages/motor-fluidos
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->

Núcleo determinista en SI para presión hidrostática, fuerza resultante sobre una placa vertical, continuidad, ecuación de energía entre dos secciones y cantidad de movimiento 1D. Los esquemas rechazan campos adicionales y valores no finitos. Las elevaciones, la presión de entrada y la pérdida de carga de energía se deben indicar explícitamente; el solver no supone pérdidas nulas.

## Dominio de validez de F1

- Líquido de densidad uniforme y flujo estacionario e incompresible.
- La placa es una compuerta rectangular plana y vertical con el borde superior horizontal: se declaran `ancho_m`, `alto_m` y `profundidad_borde_superior_m`, y el motor calcula A, h̄ e I_G = b a³/12.
- El resultado de la placa es una fuerza neta: la presión diferencial de superficie es frontal menos posterior, y debe ser no negativa en esta versión.
- La ecuación de energía no incluye bombas ni turbinas. Si la presión absoluta calculada es no positiva, el motor rechaza el caso para revisión de cavitación, separación de columna o datos/modelo.
- Cantidad de movimiento representa un volumen de control 1D con una entrada y salida y velocidades medias uniformes. El usuario declara explícitamente la suma de las fuerzas externas distintas de la pared (por ejemplo, resultantes de presión y peso); de ella se despeja la fuerza de pared. No calcula geometría ni distribución de presión en codos.

F1 no pretende cerrar todos los temas del issue. Quedan para F2: Colebrook/Swamee–Jain, pérdidas locales, Reynolds y medidores con coeficiente y fuente explícitos. F3: Buckingham π, similitud, endpoint y acoplamiento de verificación con `motor-aquai`/`motor-redes`. Hidrostática de superficies curvas, metacentro, aceleración rígida y fluidos no newtonianos siguen fuera de esta primera entrega.

## Verificación independiente (#1245)

Cada resultado se recalcula por otro camino y trae el residuo y su tolerancia; si no cierra, el motor se abstiene:

- presión y compuerta: fórmula cerrada contra la integral de p(y) por Gauss–Legendre de 3 puntos (fuerza y momento respecto de la superficie libre);
- energía: p₂ despejada en presiones contra H₁ = H₂ + h_L sumando cargas término a término, más la continuidad A₁v₁ = A₂v₂;
- cantidad de movimiento: la fuerza de pared despejada contra los flujos ṁV₂ que sale y ṁV₁ que entra, calculados por separado.

## Cotas declaradas del dominio

ρ ≤ 20 000 kg/m³, μ ≤ 1000 Pa·s, g entre 9,7 y 9,9 m/s², profundidad ≤ 11 000 m, áreas ≤ 10 000 m², Q ≤ 100 000 m³/s, presiones ≤ 1e9 Pa, elevaciones y pérdidas ≤ 10 000 m, velocidades ≤ 1000 m/s. La temperatura no es un campo: ρ y μ se declaran con su fuente (`fuente_propiedades`), que debe decir a qué temperatura corresponden.

## Ecuaciones de referencia

- `p = p₀ + ρgh`; fuerza de placa `F = (Δp₀ + ρg h̄) A` y `h_CP − h̄ = ρg I_G/F`.
- `Q = A v`; energía `p₁/(ρg)+v₁²/(2g)+z₁ = p₂/(ρg)+v₂²/(2g)+z₂+h_L`.
- Cantidad de movimiento `ΣFₓ = ṁ(V₂−V₁)`, con `ṁ=ρQ`.

Referencias de fundamento: [OpenStax, University Physics 1, §14.1–14.6](https://openstax.org/books/university-physics-volume-1/pages/14-introduction) y [OpenStax §14.6, Bernoulli](https://openstax.org/books/university-physics-volume-1/pages/14-6-bernoullis-equation). Los coeficientes de equipos de F2 deberán citar su fuente específica por tipo y rango.

## Pruebas

`python -m pytest -q packages/motor-fluidos/tests`

