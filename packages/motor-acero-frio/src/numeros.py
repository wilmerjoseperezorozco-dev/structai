"""Guardas numéricas comunes (#825). Un booleano no es una magnitud: en Python bool es subclase de int y True pasaría como 1."""
import functools
import math


def es_finito(v) -> bool:
    """Real y finito, y no booleano."""
    return not isinstance(v, bool) and math.isfinite(v)


def _sin_booleanos(f):
    """Decorador: la función rechaza un booleano en cualquiera de sus argumentos (todas son magnitudes o geometría)."""
    @functools.wraps(f)
    def g(*args, **kw):
        if any(isinstance(v, bool) for v in args) or any(isinstance(v, bool) for v in kw.values()):
            raise ValueError(f"{f.__name__}: un booleano no es una magnitud.")
        return f(*args, **kw)
    return g
