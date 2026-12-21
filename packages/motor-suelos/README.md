# motor-suelos — F1 (#1243)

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

