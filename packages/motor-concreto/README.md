# motor-concreto

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Concreto reforzado y excavación

Verificación determinista de elementos de concreto reforzado (vigas, columnas, zapatas) y de taludes de excavación, usada también por el diseño inverso. Viga, columna (uniaxial con detallado y biaxial por compatibilidad de deformaciones), losa maciza en una dirección y placa plana en dos direcciones con punzonamiento, sueltas desde las demandas del ingeniero (#445). Muro de contención en voladizo (estándar o con dentellón): dimensiones, estabilidad estática y sísmica y refuerzo.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | NSR-10 Título C; NSR-10 Título H |
| Endpoints | 24 (21 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 766 funciones en 88 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/concreto/columna` | SolicitudColumnaConcreto | ResultadoColumnaConcreto | Diseño de una columna a flexo-compresión uniaxial (NSR-10 C.10, C.21) |
| POST | `/concreto/columna-biaxial` | SolicitudColumnaBiaxial | ResultadoColumnaBiaxial | Columna rectangular a flexo-compresión biaxial por compatibilidad de deformaciones (NSR-10 C.10.2, C.10.3) |
| POST | `/concreto/despiece` | SolicitudDespiece | ResultadoDespiece | Despiece del acero del proyecto: traslapos C.12.15 y compra de mínima longitud (ILP) por diámetro |
| POST | `/concreto/embebidos` | SolicitudEmbebidos | ResultadoEmbebidos | ¿Cabe la tubería en la losa, viga, muro o columna? Hidráulica, sanitaria y eléctrica (NSR-10 C.6.3 y C.8.13.7) |
| POST | `/concreto/excavacion-vecinos` | SolicitudVecinos | ResultadoVecinos | Asentamiento del vecino de una excavación: envolvente empírica, tamizado y distorsión (NSR-10 H.5.1.3.2) |
| POST | `/concreto/figuras-acero` | SolicitudFiguras | ResultadoFiguras | Longitudes normativas de una barra (ld, traslapos, ldh, ganchos, doblado) y verificación del detalle |
| POST | `/concreto/losa-abertura` | SolicitudAberturaRapida | ResultadoAberturaRapida | ¿Se puede abrir este hueco en la losa sin un análisis especial? Regla rápida (NSR-10 C.13.4.2) |
| POST | `/concreto/losa-clasificacion` | SolicitudClasificacionLosa | ResultadoClasificacionLosa | ¿La losa trabaja en una o en dos direcciones? Regla que manda, áreas aferentes y con qué cálculo seguir (NSR-10 C.13.1.6) |
| POST | `/concreto/losa-colaborante` | SolicitudLosaColaborante | ResultadoLosaColaborante | Losa con lámina colaborante (metaldeck): vaciado, sección compuesta, pernos y flecha (NSR-10 F.4.7) |
| POST | `/concreto/losa-dos-direcciones` | SolicitudLosaDosDirecciones | ResultadoLosaDosDirecciones | Placa plana maciza en dos direcciones: diseño directo por franjas y punzonamiento (NSR-10 C.13.6, C.11.11) |
| POST | `/concreto/losa-flecha` | SolicitudFlechaLosa | ResultadoFlechaLosa | Flecha inmediata y a largo plazo de una losa en una dirección, maciza o nervada (NSR-10 C.9.5.2) |
| POST | `/concreto/losa-nervada` | SolicitudLosaNervada | ResultadoLosaNervada | Losa aligerada en una dirección: geometría C.8.13, nervio, loseta, cortante y riostras |
| POST | `/concreto/losa-placa` | SolicitudLosaPlaca | ResultadoLosaPlaca | Losa maciza con aberturas, sobre vigas, muros o columnas, por elementos finitos (NSR-10 C.13.4.1 y C.11.11.6) |
| POST | `/concreto/losa-sobre-vigas` | SolicitudLosaSobreVigas | ResultadoLosaSobreVigas | Losa maciza o reticular (waffle) en dos direcciones sobre vigas rígidas o muros (NSR-10 C.13.9) |
| POST | `/concreto/losa-una-direccion` | SolicitudLosaUnaDireccion | ResultadoLosaUnaDireccion | Losa maciza en una dirección: espesor, momentos por coeficientes, refuerzo y cortante (NSR-10 C.9.5, C.13.5.5.3) |
| POST | `/concreto/muro-contencion` | SolicitudMuro | ResultadoMuro | Muro de contención en voladizo: dimensiones, estabilidad, sismo y refuerzo (NSR-10 H.6 y Título C) |
| POST | `/concreto/pantalla-multinivel` | SolicitudPantallaMultinivel | ResultadoPantallaMultinivel | Pantalla con varios apoyos: envolvente aparente, cargas en puntales o anclajes, etapas y anclaje (NSR-10 H.5.1.2) |
| POST | `/concreto/pedestal` | SolicitudPedestal | ResultadoPedestal | Pedestal cuadrado bajo columna: refuerzo mínimo que cumple compresión, aplastamiento, esbeltez y cortante por fricción |
| GET | `/concreto/salud` | — | sin esquema | Salud |
| POST | `/concreto/tablestaca` | SolicitudTablestaca | ResultadoTablestaca | Tablestaca o pantalla en voladizo o con un apoyo, con estratos, freático, sifonamiento y falla de fondo (NSR-10 H.5) |
| POST | `/concreto/talud` | SolicitudTalud | sin esquema | Estabilidad de talud de excavación por Bishop (NSR-10 H.2.4) |
| POST | `/concreto/transporte-acero` | SolicitudTransporte | ResultadoTransporte | ¿Cabe el despiece en el vehículo? Corte en tienda, empalmes con traslapo clase B, viajes, combustible y CO₂ |
| POST | `/concreto/viga` | SolicitudVigaConcreto | ResultadoVigaConcreto | Diseño de una viga de pórtico desde sus demandas (NSR-10 C.10, C.11, C.21) |
| POST | `/concreto/zapata` | SolicitudZapata | sin esquema | Diseño de zapata aislada (NSR-10 C.11, C.15, H.4) |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Columna biaxial solo como verificación de resistencia con momentos ya magnificados, sin detallado sísmico; la curva uniaxial interpola sobre una malla de c y puede sobrestimar φMn hasta 1,05 % cerca de εt = 0,002 (#445). Viga de una capa por cara, sin deflexiones (#292). Losa maciza en una dirección por coeficientes de C.13.5.5.3 y placa plana en dos direcciones por diseño directo de C.13.6 (fuera de su dominio no calculan); las deflexiones calculadas siguen pendientes (#713).
- Aligerada en una dirección por coeficientes, sin muros pesados paralelos al nervio; losa maciza o reticular solo SOBRE vigas rígidas o muros (C.13.9): el reticular celulado sobre columnas, con ábacos o capiteles, no se calcula. Losa colaborante con la lámina que declara quien consulta, sin arrugamiento del alma, incendio ni cargas concentradas.
- Tuberías embebidas a lo largo del elemento (C.6.3); los pases que atraviesan vigas y las aberturas de losa (C.13.4) no se verifican.
- Muro de contención con relleno drenado, sin empuje de agua, estabilidad general, asentamientos ni longitudes de desarrollo; contrafuertes, bandeja y tirantes no tienen entrada en la API.

### Cómo correr las pruebas

```bash
cd packages/motor-concreto
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
