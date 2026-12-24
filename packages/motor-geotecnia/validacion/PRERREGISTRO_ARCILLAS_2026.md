# Prerregistro: contraste con 2.148 arcillas del mundo (#136)

Escrito el 2026-12-24, **antes** de calcular nada con estos datos.

- **Datos:** Kootahi (2026), Zenodo 22763430, licencia CC BY 4.0. Los archivos no se versionan.
- **La base no trae asentamientos medidos ni Cc.** No puede validar el asentamiento del motor. Sí permite medir una decisión del usuario: poner σ'p = σ'0 cuando no hay ensayo.

## Preguntas

1. **Coherencia física.** Con el suelo saturado, `motor-suelos` da S = w·Gs/e. ¿Qué parte de los registros exige un Gs entre 2,5 y 2,9 para llegar a S = 1? Los demás se marcan, no se corrigen. También IP = LL − LP y IL = (w − LP)/IP, con tolerancia de 1 punto y 0,02.
2. **Rechazos.** ¿Cuántos registros tienen σ'p < σ'0, que `motor-geotecnia` rechaza?
3. **Costo de suponer arcilla normalmente consolidada.** Asentamiento con σ'p = σ'0 dividido por el asentamiento con el σ'p medido, para Δσ de 25, 50, 100 y 200 kPa y Cr/Cc de 0,1 y 0,2. Cc y el espesor se cancelan. Se informa mediana y percentiles 10 y 90, por clase de plasticidad.
4. **Clasificación.** Clase USCS de `motor-geopot` por LL e IP (solo la línea A y LL = 50). La base no trae la clase, así que es un conteo y no una validación.

## Reglas

- Los registros de un mismo sitio no son independientes: la mediana global se acompaña de la mediana entre sitios (primero la mediana de cada sitio).
- Nada de esto cambia coeficientes del motor. No hay veredicto de calibración.
- **Predicción:** con Δσ = 50 kPa la suposición sobrestima el asentamiento más de 2 veces en la mediana.
