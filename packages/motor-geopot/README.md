# motor-geopot

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## GeoPot — laboratorio y sísmica

Clasificación de suelos (USCS, AASHTO), Proctor, CBR, corte directo, triaxial UU/CU/CD (c, φ, su con su error estándar) y consolidación (Cc, Cr, σ'p, OCR, Cv), con los parámetros listos para geotecnia y pilotes; volumen de tierra en banco, suelto y compactado por masa seca; ensayos de concreto y agregados, y coeficientes sísmicos Aa, Av, Ae y Ad por municipio (NSR-10 Apéndice A-4).

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | NSR-10 Título A, Apéndice A-4 (zonificación por municipio); ACI 318; NTC 174; ASTM / INV E |
| Endpoints | 17 (17 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 168 funciones en 13 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/geopot/espectro` | EspectroRequest | EspectroResponse | Espectro elástico de diseño NSR-10 A.2.6 por municipio, perfil de suelo y grupo de uso |
| POST | `/geopot/laboratorio/agregados/fino` | AgregadoFinoRequest | AgregadoFinoResponse | Verificación de agregado fino / arena (NTC 174/237/77) |
| POST | `/geopot/laboratorio/agregados/grueso` | AgregadoGruesoRequest | AgregadoGruesoResponse | Verificación de agregado grueso (NTC 174/237/218) |
| POST | `/geopot/laboratorio/concreto` | ConcretoRequest | ConcretoResponse | Informe completo de ensayo de concreto (NTC 673/396, conformidad ACI 318/NSR-10) |
| POST | `/geopot/laboratorio/mezcla` | MezclaACIRequest | MezclaACIResponse | Diseño de mezcla de concreto (ACI 211.1, referencial) |
| POST | `/geopot/laboratorio/suelos/aashto` | AASHTORequest | AASHTOResponse | Clasificación AASHTO M145 |
| POST | `/geopot/laboratorio/suelos/cbr` | CBRRequest | CBRResponse | CBR de laboratorio (INV E-148) + espesor referencial de pavimento |
| POST | `/geopot/laboratorio/suelos/consolidacion` | motor_geopot__consolidacion__SolicitudConsolidacion | motor_geopot__schemas_salida__ResultadoConsolidacion | Consolidación unidimensional: Cc, Cr, σ'p (Casagrande y Pacheco Silva), OCR y Cv (Taylor y Casagrande) (INV E-151) |
| POST | `/geopot/laboratorio/suelos/corte-directo` | SolicitudCorteDirecto | ResultadoCorteDirecto | Corte directo: envolvente de Mohr-Coulomb, c y φ de pico y residual (INV E-154) |
| POST | `/geopot/laboratorio/suelos/granulometria` | GranulometriaRequest | GranulometriaResponse | Granulometría por tamizado (INV E-123 / NTC 77) |
| POST | `/geopot/laboratorio/suelos/proctor` | ProctorRequest | ProctorResponse | Compactación Proctor (INV E-141/142) |
| POST | `/geopot/laboratorio/suelos/triaxial` | SolicitudTriaxial | ResultadoTriaxial | Triaxial UU/CU/CD: círculos de Mohr, su, c y φ en totales y efectivos (INV E-153) |
| POST | `/geopot/laboratorio/suelos/uscs` | USCSRequest | USCSGrueso \| USCSFino | Clasificación USCS (ASTM D2487) |
| GET | `/geopot/salud` | — | SaludGeoPot | Salud |
| POST | `/geopot/sismica` | ZonaSismicaRequest | SismicaMunicipio \| SismicaDepartamento | Zona sísmica NSR-10 por municipio (Apéndice A-4) |
| GET | `/geopot/sismica/resumen` | — | ResumenZonasResponse | Resumen nacional de zonas sísmicas |
| POST | `/geopot/tierras/estados-volumetricos` | SolicitudEstadosVolumetricos | ResultadoEstadosVolumetricos | Volumen en banco, suelto y compactado por masa seca, sin factores típicos (#1460) |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- USCS (ASTM D2487) y AASHTO M145 responden 422 si falta un dato que la norma pide (límites de Atterberg, D10–D60, tamices N.º 10 y 40); la condición de orgánico solo se evalúa con el LL secado al horno (src/lab_suelos.py).
- /geopot/sismica usa el Apéndice A-4 por municipio; con solo el departamento devuelve el rango y pide el municipio. Guamal sigue sin resolver (#189).
- El contrato uniforme cubre /geopot/sismica; los ensayos de laboratorio devuelven su formato propio, salvo corte directo y triaxial, con salida totalmente tipada.
- Corte directo y triaxial (#447): envolvente lineal en el rango ensayado, sin extrapolar; si c sale negativo se informa y se agrega el ajuste por el origen. Consolidación: σ'p por Casagrande sale en mediana 21 % por encima del quiebre de asíntotas en curvas redondeadas (criterio preregistrado NO PASA, 122/200); a los motores pasa el menor entre Casagrande y Pacheco Silva. Falta la prueba ciega de σ'p con curvas reales (src/consolidacion.py).
- Estados volumétricos (#1460): exige densidades medidas o el Proctor y el grado de compactación del proyecto; no trae factores de esponjamiento típicos ni cuenta pérdidas, descapote o material no apto (src/estados_volumetricos.py).

### Cómo correr las pruebas

```bash
cd packages/motor-geopot
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
