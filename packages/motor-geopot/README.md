# motor-geopot

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## GeoPot — laboratorio y sísmica

Clasificación de suelos (USCS, AASHTO), Proctor, CBR, ensayos de concreto y agregados, y zonificación sísmica NSR-10 por departamento.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | NSR-10 Título A (zonificación); ACI 318; NTC 174; ASTM / INV E |
| Endpoints | 12 (0 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | no |
| Pruebas del paquete | 68 funciones en 3 archivos |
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
| POST | `/geopot/sismica` | ZonaSismicaRequest | sin esquema | Clasificación sísmica NSR-10 por departamento |
| GET | `/geopot/sismica/resumen` | — | sin esquema | Resumen nacional de zonas sísmicas |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Ninguno documentado todavía en `docs/motores.json`. Que no haya límites escritos no significa que no existan.

### Cómo correr las pruebas

```bash
cd packages/motor-geopot
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
