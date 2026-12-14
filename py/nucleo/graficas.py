"""Muestreo numérico de funciones para graficar (sin NumPy, apto para Pyodide)."""

import math

import sympy as sp


def evaluador(expr, variables):
    """Función de Python que evalúa ``expr``; devuelve None si no es real o finito."""
    fn = sp.lambdify(variables, expr, modules=["math", "mpmath", "sympy"])

    def f(*valores):
        try:
            v = fn(*valores)
            if isinstance(v, sp.Basic):
                v = complex(v.evalf())
            v = complex(v)
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            return None
        if abs(v.imag) > 1e-9 * max(1.0, abs(v.real)):
            return None
        r = v.real
        return r if math.isfinite(r) else None

    return f


def linspace(a, b, n):
    if n == 1:
        return [a]
    paso = (b - a) / (n - 1)
    return [a + i * paso for i in range(n)]


def _percentil(valores, p):
    ordenados = sorted(valores)
    k = (len(ordenados) - 1) * p / 100
    i = int(k)
    j = min(i + 1, len(ordenados) - 1)
    return ordenados[i] + (ordenados[j] - ordenados[i]) * (k - i)


def muestrear(expr, var, a, b, n=800):
    """Puntos (xs, ys) de y = expr en [a, b]; corta la curva en asíntotas verticales."""
    f = evaluador(expr, [var])
    xs = linspace(float(a), float(b), n)
    ys = [f(x) for x in xs]
    finitos = [y for y in ys if y is not None]
    rango_y = None
    if len(finitos) >= 2:
        bajo, alto = _percentil(finitos, 2), _percentil(finitos, 98)
        escala = max(alto - bajo, 1e-12)
        for i in range(1, len(ys)):
            if ys[i] is not None and ys[i - 1] is not None and abs(ys[i] - ys[i - 1]) > 10 * escala:
                ys[i] = None
        margen = 0.15 * max(alto - bajo, 1.0)
        rango_y = [bajo - margen, alto + margen]
    return {"x": xs, "y": ys, "rango_y": rango_y}


def superficie(expr, vx, vy, ax, bx, ay, by, n=40, dentro=None):
    """Malla z = expr(x, y). ``dentro(x, y)`` opcional limita la región."""
    f = evaluador(expr, [vx, vy])
    xs = linspace(float(ax), float(bx), n)
    ys = linspace(float(ay), float(by), n)
    z = []
    for y in ys:
        fila = []
        for x in xs:
            fila.append(f(x, y) if dentro is None or dentro(x, y) else None)
        z.append(fila)
    return {"x": xs, "y": ys, "z": z}
