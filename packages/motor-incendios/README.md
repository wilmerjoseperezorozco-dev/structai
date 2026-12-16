# motor-incendios

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Protección contra incendios

Red de rociadores y gabinetes: hidráulica Hazen-Williams, verificación de bomba y NPSH, tanque, optimización de diámetros y geometría desde los pórticos.

| Ficha | |
|---|---|
| Estado | **sin endpoint** |
| Normas y métodos | NSR-10 Títulos J y K; Parámetros NFPA (solo valores numéricos) |
| Endpoints | 0 (0 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 102 funciones en 10 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Límites conocidos

- Sin endpoint: espera la verificación de la fase F0 por el responsable del proyecto (#336).
- Los precios reales no viajan con el repositorio.

### Cómo correr las pruebas

```bash
cd packages/motor-incendios
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
