# motor-suelos — F1 (#1243)

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Mecánica de suelos (relaciones de fase y esfuerzos efectivos)

Fundamento de suelos (#1243 F1): porosidad, saturación y pesos unitarios seco, natural, saturado y sumergido desde Gs, e y w, verificados con el diagrama de fases; perfil 1D de esfuerzo total, presión de poros y esfuerzo efectivo en estratos con nivel freático, verificado con pesos unitarios efectivos y con la suma de γᵢhᵢ en la base.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | Mecánica de suelos elemental: n = e/(1+e), S·e = w·Gs, γd = Gs·γw/(1+e), σ′ = σv − u (Terzaghi) |
| Endpoints | 2 (2 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 9 funciones en 1 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/suelos/fases` | EntradaFases | ResultadoFasesMotor | Relaciones de fase (n, S, γd, γ, γsat, γ′) desde Gs, e y w, verificadas con el diagrama de fases |
| POST | `/suelos/perfil` | SolicitudPerfil | ResultadoPerfilMotor | Perfil 1D de σv, u y σ′ en estratos con nivel freático, condición hidrostática |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Tres fases sin aire ocluido; Gs, e, w y los pesos unitarios los declara el usuario con su fuente (no reemplaza ensayos).
- Condición hidrostática sin flujo ni capilaridad; permeabilidad, redes de flujo y consolidación quedan para F2 y F3.

### Cómo correr las pruebas

```bash
cd packages/motor-suelos
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->

Paquete determinista independiente para relaciones de fase y perfil 1D de esfuerzo vertical total `σv`, presión de poros hidrostática `u` y esfuerzo efectivo `σ′`. Todas las propiedades del suelo y del agua se reciben declaradas, con identificador de fuente; los valores se expresan en SI (m, kN/m³ y kPa = kN/m²). Los modelos prohíben campos extra y NaN/inf.

## Dominio de validez de F1

- Relaciones de fase con `Gs`, `e`, `w` y `γw`: rechaza estados que implican `S > 1`; no corrige entradas.
- Perfil estratificado 1D con `γ` sobre el freático y `γsat` bajo este; `u=γw(z−zw)` bajo el freático y cero encima.
- Presión positiva hacia abajo, sin succión/capilaridad, sin filtración ascendente/descendente y sin esfuerzo horizontal.
- El nivel freático y cada profundidad de consulta deben quedar dentro del perfil declarado.

F1 no reemplaza ensayos ni identifica parámetros. F2 deberá incorporar permeámetros, permeabilidad equivalente y redes de flujo; F3 tratará consolidación/trayectorias y endpoints, conforme al issue. Empujes Rankine/Coulomb y análisis sísmico requieren contratos y validación propios; no quedan cubiertos por estos dos cálculos.

## Verificación independiente (#1245) y API

- Fases: se arma el diagrama de fases con Vs = 1 m³ y de sus volúmenes y pesos se recalculan w, e, n, S y los pesos unitarios; deben coincidir con las fórmulas cerradas.
- Perfil: σ′ se calcula también con pesos unitarios efectivos (γ sobre el freático, γsat − γw bajo él) y se exige σv − u = σ′ en cada cota; σv en la base se compara con q₀ + Σγᵢhᵢ tramo a tramo.
- Cotas declaradas: 1 ≤ Gs ≤ 4, e y w ≤ 15, 9,7 ≤ γw ≤ 10,2 kN/m³, 5 ≤ γ ≤ 30 kN/m³, γsat > γw, espesores ≤ 200 m, q₀ ≤ 10 000 kPa.
- Endpoints: `POST /suelos/fases` y `POST /suelos/perfil`.

## Ecuaciones

`n=e/(1+e)`, `S=w·Gs/e`, `γd=Gs·γw/(1+e)`, `γ=γd(1+w)`, `γsat=(Gs+e)γw/(1+e)`, `γ′=γsat−γw`; en el perfil, `σv=q₀+∫γ dz`, `u=γw max(z−zw,0)`, `σ′=σv−u`.

Fundamentos para contraste: [MIT OpenCourseWare, Soil Behavior](https://ocw.mit.edu/courses/1-322-soil-behavior-spring-2005/), y Terzaghi, Peck & Mesri, *Soil Mechanics in Engineering Practice*, 3.ª ed. Los parámetros de entrada deben provenir de ensayos o una fuente de proyecto que se registre en las siguientes fases.

## Pruebas

`python -m pytest -q packages/motor-suelos/tests`

