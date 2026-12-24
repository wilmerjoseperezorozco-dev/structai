# motor-suelos — F1 (#1243)

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Mecánica de suelos (fases, esfuerzos, flujo, empujes, consolidación y resistencia)

Fundamento de suelos (#1243 F1): porosidad, saturación y pesos unitarios seco, natural, saturado y sumergido desde Gs, e y w, verificados con el diagrama de fases; perfil 1D de esfuerzo total, presión de poros y esfuerzo efectivo en estratos con nivel freático, verificado con pesos unitarios efectivos y con la suma de γᵢhᵢ en la base. Flujo (#1243 F2): permeámetros de carga constante y variable (verificados por Darcy y por integración RK4), permeabilidad equivalente de estratos, filtración vertical con u, σ′ y sifonamiento (verificada por pesos efectivos con fuerza de filtración) y red de flujo 2D bajo tablestaca por Laplace con caudal, gradiente de salida y levantamiento de Terzaghi (verificada por conservación de masa y con una malla de control). Empujes (#1243 F2): Rankine activo, pasivo y en reposo por estratos con freático, sobrecarga y grieta de tracción (verificado con Mohr-Coulomb en cada cota y Simpson), y Coulomb o Mononobe-Okabe con trasdós y relleno inclinados (verificado con la cuña de prueba). Consolidación y resistencia (#1243 F3): asentamiento primario con la curva e–log σ′ (recompresión, virgen o ambos) por subcapas, tiempo de Terzaghi verificado con Crank-Nicolson y consolidación secundaria; trayectorias s′–t y p′–q de triaxiales drenados y no drenados con A y B de Skempton y falla verificada por tangencia con Mohr-Coulomb; envolvente c′, φ′ ajustada a varios ensayos.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | Mecánica de suelos elemental: n = e/(1+e), S·e = w·Gs, γd = Gs·γw/(1+e), σ′ = σv − u (Terzaghi); Darcy, ecuación de Laplace y levantamiento de Terzaghi; Rankine, Coulomb, Jaky y Mononobe-Okabe; Consolidación de Terzaghi, Skempton y Mohr-Coulomb |
| Endpoints | 10 (10 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 46 funciones en 5 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/suelos/consolidacion` | motor_suelos__consolidacion__SolicitudConsolidacion | ResultadoConsolidacionMotor | Asentamiento por consolidación (e–log σ′), tiempo de Terzaghi verificado con Crank-Nicolson y secundaria |
| POST | `/suelos/empuje-coulomb` | SolicitudCoulomb | ResultadoCoulombMotor | Empuje de Coulomb o Mononobe-Okabe con trasdós y relleno inclinados, verificado con la cuña de prueba |
| POST | `/suelos/empuje-rankine` | SolicitudRankine | ResultadoRankineMotor | Empuje de Rankine activo, pasivo o en reposo por estratos, con agua, sobrecarga y grieta; verificado con Mohr-Coulomb |
| POST | `/suelos/envolvente` | SolicitudEnvolvente | ResultadoEnvolventeMotor | Envolvente de Mohr-Coulomb (c′, φ′) ajustada a varios ensayos de falla |
| POST | `/suelos/fases` | EntradaFases | ResultadoFasesMotor | Relaciones de fase (n, S, γd, γ, γsat, γ′) desde Gs, e y w, verificadas con el diagrama de fases |
| POST | `/suelos/filtracion` | SolicitudFiltracion | ResultadoFiltracionMotor | Flujo vertical en estratos: k equivalentes, pérdidas, u y σ′ con filtración, sifonamiento |
| POST | `/suelos/perfil` | SolicitudPerfil | ResultadoPerfilMotor | Perfil 1D de σv, u y σ′ en estratos con nivel freático, condición hidrostática |
| POST | `/suelos/permeametro` | SolicitudPermeametro | ResultadoPermeametroMotor | Permeabilidad por permeámetro de carga constante o variable, verificada por Darcy o integración RK4 |
| POST | `/suelos/red-flujo` | SolicitudRedFlujo | ResultadoRedFlujoMotor | Red de flujo 2D bajo tablestaca (Laplace): caudal, gradiente de salida, sifonamiento y levantamiento |
| POST | `/suelos/trayectoria` | SolicitudTrayectoria | ResultadoTrayectoriaMotor | Trayectoria de esfuerzos s′–t y p′–q de un triaxial drenado o no drenado (Skempton), con la falla en Mohr-Coulomb |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Tres fases sin aire ocluido; Gs, e, w y los pesos unitarios los declara el usuario con su fuente (no reemplaza ensayos).
- El perfil de /suelos/perfil es hidrostático, con franja capilar saturada opcional (χ = 1); el flujo vertical va en /suelos/filtracion.
- Red de flujo solo con una tablestaca en un estrato homogéneo (anisótropo) sobre base impermeable; el resultado se corrige por error de malla del lado seguro y se contrasta con la solución exacta por transformación conforme (con anchos distintos, solo el caudal; al gradiente se le suma un margen de 3 %); se abstiene si no converge o si el dominio es muy angosto.
- Coulomb solo con suelo granular seco y homogéneo; pasivo con δ > φ′/3 sobrestima Kp (advertencia); Mononobe-Okabe solo activo con kh y kv declarados.
- Consolidación 1D con cv constante y exceso inicial uniforme; se abstiene si σ′p < σ′0 o Cr ≥ Cc.
- Trayectorias solo de triaxial de compresión con σ3 constante y A constante; la envolvente exige dos o más ensayos (uno solo con c′ = 0 declarado).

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

