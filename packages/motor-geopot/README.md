# motor-geopot

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## GeoPot — laboratorio y sísmica

Clasificación de suelos (USCS, AASHTO), Proctor, CBR, ensayos de concreto y agregados, y coeficientes sísmicos Aa, Av, Ae y Ad por municipio (NSR-10 Apéndice A-4).

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | NSR-10 Título A, Apéndice A-4 (zonificación por municipio); ACI 318; NTC 174; ASTM / INV E |
| Endpoints | 12 (0 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 79 funciones en 3 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en Cloud Run | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/geopot/laboratorio/agregados/fino` | AgregadoFinoRequest | sin esquema | Verificación de agregado fino / arena (NTC 174/237/77) |
| POST | `/geopot/laboratorio/agregados/grueso` | AgregadoGruesoRequest | sin esquema | Verificación de agregado grueso (NTC 174/237/218) |
| POST | `/geopot/laboratorio/concreto` | ConcretoRequest | sin esquema | Informe completo de ensayo de concreto (NTC 673/396, conformidad ACI 318/NSR-10) |
| POST | `/geopot/laboratorio/mezcla` | MezclaACIRequest | sin esquema | Diseño de mezcla de concreto (ACI 211.1, referencial) |
| POST | `/geopot/laboratorio/suelos/aashto` | AASHTORequest | sin esquema | Clasificación AASHTO M145 |
| POST | `/geopot/laboratorio/suelos/cbr` | CBRRequest | sin esquema | CBR de laboratorio (INV E-148) + espesor referencial de pavimento |
| POST | `/geopot/laboratorio/suelos/granulometria` | GranulometriaRequest | sin esquema | Granulometría por tamizado (INV E-123 / NTC 77) |
| POST | `/geopot/laboratorio/suelos/proctor` | ProctorRequest | sin esquema | Compactación Proctor (INV E-141/142) |
| POST | `/geopot/laboratorio/suelos/uscs` | USCSRequest | sin esquema | Clasificación USCS (ASTM D2487) |
| GET | `/geopot/salud` | — | sin esquema | Salud |
| POST | `/geopot/sismica` | ZonaSismicaRequest | sin esquema | Zona sísmica NSR-10 por municipio (Apéndice A-4) |
| GET | `/geopot/sismica/resumen` | — | sin esquema | Resumen nacional de zonas sísmicas |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- USCS (ASTM D2487) y AASHTO M145 responden 422 si falta un dato que la norma pide (límites de Atterberg, D10–D60, tamices N.º 10 y 40); la condición de orgánico solo se evalúa con el LL secado al horno (src/lab_suelos.py).
- /geopot/sismica usa el Apéndice A-4 por municipio; con solo el departamento devuelve el rango y pide el municipio. Guamal sigue sin resolver (#189).
- El contrato uniforme cubre /geopot/sismica; los ensayos de laboratorio devuelven su formato propio.

### Cómo correr las pruebas

```bash
cd packages/motor-geopot
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
