# motor-geometria

Base geométrica de los demás motores (épica #1282). Van las fases G0 (#1283) y G1 (#1284).

- **Dos caminos.** Cada resultado se calcula por dos métodos que no comparten fórmula y la respuesta trae la diferencia.
  Si no coinciden dentro de la tolerancia, no sale ningún número.
- **Condicionamiento.** Se informa cuánto se amplifica un error de los datos. Por encima de 10⁶ el motor se abstiene; entre
  100 y 10⁶ avisa.
- **LLA.** El caso ambiguo declara 0, 1 o 2 triángulos y no elige entre ellos.
- **Ángulos exactos.** Las conversiones se hacen en fracciones y se redondea una sola vez: nunca sale 59′60″.
- **Cotejo publicado.** D. Ortiz Soto, *Análisis de Estructuras: Problemas Resueltos* (2014), ejercicios 1.1 y 2.6, en
  `tests/test_motor_geometria.py`. Los triángulos se comprueban además con 1000 figuras al azar fabricadas desde coordenadas.
