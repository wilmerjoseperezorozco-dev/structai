# Sandbox de la herramienta ejecutar_python del experimento #648.
# Misma versión de Python (3.12.10) y mismas librerías numéricas que .venv-motores, base fijada por digest.
# El aislamiento lo dan las banderas de `docker run` en arnes.py (sin red, raíz de solo lectura, sin
# capacidades, usuario sin privilegios, límites de memoria/CPU/procesos), no esta imagen.
FROM python:3.12.10-slim@sha256:fd95fa221297a88e1cf49c55ec1828edd7c5a428187e67b5d1805692d11588db
RUN pip install --no-cache-dir numpy==2.2.6 scipy==1.13.1 sympy==1.14.0 mpmath==1.3.0
USER 65534:65534
WORKDIR /trabajo
