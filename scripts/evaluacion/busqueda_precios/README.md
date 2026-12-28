# Examen de la búsqueda de precios

Mide si `buscar_precios_apu` encuentra la fila correcta, sin modelo de lenguaje.

- **Grupo M:** 26 preguntas escritas a mano, como las haría un usuario, con el patrón que debe aparecer.
- **Grupos I, A y N:** 40 insumos, 30 actividades y 30 artículos de catálogo nacional tomados al azar (semilla 1599) de la copia local de la base.
- **Medida:** la fila correcta aparece entre las primeras 8 (y entre las primeras 3). Se mide con la función que usa el chat.
- **Ajuste y prueba:** las pares ajustan; las impares se miran una sola vez, al final.
- **Regla fijada antes:** se adopta el cambio si en la mitad de prueba M sube y ningún otro grupo baja más de una pregunta.

Uso: `python examen.py CARPETA_PARQUET pares|impares|todas`. Consulta la base real con `SUPABASE_*` del entorno.
