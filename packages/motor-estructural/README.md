# motor-estructural

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Motor estructural (BIM)

Análisis estructural a partir de modelos BIM con verificación NSR-10.

| Ficha | |
|---|---|
| Estado | **apagado en producción** |
| Normas y métodos | NSR-10 |
| Endpoints | 0 (0 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 32 funciones en 2 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Límites conocidos

- Apagado en producción por falta de RAM (AWS Lambda, 2 GB) (ENABLE_ESTRUCTURAL=false en apps/api/main.py).

### Cómo correr las pruebas

```bash
cd packages/motor-estructural
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
