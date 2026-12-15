"""Explicación legible de cómo se resolvió una derivada o una integral."""

import dataclasses
import re

import sympy as sp
from sympy.integrals.manualintegrate import integral_steps


def _en_espanol(latex):
    """Notación de los libros en español: sen y arcsen en lugar de sin y arcsin."""
    latex = latex.replace(r"\arcsin", r"\operatorname{arcsen}")
    return re.sub(r"\\sin(?![a-zA-Z])", r"\\operatorname{sen}", latex)


def L(expr):
    """LaTeX con notación de libro (ln en lugar de log, sen en lugar de sin)."""
    return _en_espanol(sp.latex(expr, ln_notation=True, inv_trig_style="full"))


def L_primitiva(expr):
    """Como L, pero una fracción con numerador largo se escribe como coeficiente:
    (1/20)(√5 − 1) ln(…) en lugar de una sola fracción enorme. Así la fórmula se
    puede partir en varias líneas (en pantalla y al imprimir)."""
    return _en_espanol(sp.latex(expr, ln_notation=True, inv_trig_style="full", long_frac_ratio=3))


# ---------------------------------------------------------------------------
# Derivadas: reglas que intervienen
# ---------------------------------------------------------------------------


def reglas_derivada(f, var):
    """Reglas de derivación presentes en ``f`` (suma, producto, cociente, cadena...)."""
    reglas = []

    def agregar(r):
        if r not in reglas:
            reglas.append(r)

    def visitar(e):
        if not e.has(var):
            return
        if e.is_Add:
            agregar("Regla de la suma: (u ± v)' = u' ± v'")
        elif e.is_Mul:
            dependientes = [a for a in e.args if a.has(var)]
            denominador = [a for a in dependientes if a.is_Pow and a.exp.is_negative]
            if denominador and len(dependientes) > 1:
                agregar("Regla del cociente: (u/v)' = (u'v − uv')/v²")
            elif len(dependientes) > 1:
                agregar("Regla del producto: (uv)' = u'v + uv'")
        elif e.is_Pow:
            if e.exp.has(var):
                agregar("Derivada de exponencial: (aᵘ)' = aᵘ·ln(a)·u'")
            else:
                agregar("Regla de la potencia: (uⁿ)' = n·uⁿ⁻¹·u'")
            if e.base != var and e.base.has(var):
                agregar("Regla de la cadena: (f(g(x)))' = f'(g(x))·g'(x)")
        elif isinstance(e, sp.Function) and e.args and e.args[0] != var:
            agregar("Regla de la cadena: (f(g(x)))' = f'(g(x))·g'(x)")
        for a in e.args:
            visitar(a)

    visitar(f)
    return reglas


# ---------------------------------------------------------------------------
# Integrales: sustitución, partes y fracciones parciales
# ---------------------------------------------------------------------------

_U = sp.Symbol("u")


def _elegir_alternativa(regla):
    """Entre alternativas equivalentes, la de sustitución más sencilla (como en un libro)."""
    alternativas = list(regla.alternatives)
    planas = []
    for a in alternativas:
        if type(a).__name__ == "AlternativeRule":
            planas.extend(a.alternatives)
        else:
            planas.append(a)
    sustituciones = [a for a in planas if type(a).__name__ == "URule"]
    if sustituciones:
        return min(sustituciones, key=lambda r: sp.count_ops(r.u_func))
    return planas[0]


def _recorrer(regla, var, pasos, profundidad=0):
    if profundidad > 6 or not dataclasses.is_dataclass(regla):
        return
    nombre = type(regla).__name__
    if nombre == "AlternativeRule":
        _recorrer(_elegir_alternativa(regla), var, pasos, profundidad)
        return
    if nombre == "URule":
        u = regla.u_func
        du = sp.diff(u, regla.variable)
        nueva = regla.substep.integrand.subs(regla.u_var, _U)
        pasos.append({
            "texto": "Sustitución (cambio de variable):",
            "latex": rf"u = {L(u)},\quad du = {L(du)}\,d{L(regla.variable)}"
                     rf"\;\Rightarrow\; \int {L(nueva)}\,du",
        })
        _recorrer(regla.substep, _U, pasos, profundidad + 1)
        return
    if nombre == "PartsRule":
        v = sp.integrate(regla.dv, regla.variable)
        d = L(regla.variable)
        pasos.append({
            "texto": "Integración por partes  ∫u dv = uv − ∫v du:",
            "latex": rf"u = {L(regla.u)},\quad dv = {L(regla.dv)}\,d{d},\quad "
                     rf"du = {L(sp.diff(regla.u, regla.variable))}\,d{d},\quad v = {L(v)}",
        })
        if regla.second_step is not None:
            _recorrer(regla.second_step, var, pasos, profundidad + 1)
        return
    if nombre == "CyclicPartsRule":
        pasos.append({
            "texto": "Por partes dos veces: la integral original reaparece y se despeja.",
            "latex": "",
        })
        return
    if nombre == "TrigSubstitutionRule":
        pasos.append({
            "texto": "Sustitución trigonométrica:",
            "latex": rf"{L(regla.variable)} = {L(regla.func)}",
        })
        return
    for campo in dataclasses.fields(regla):
        valor = getattr(regla, campo.name)
        for sub in valor if isinstance(valor, (list, tuple)) else [valor]:
            if dataclasses.is_dataclass(sub) and hasattr(sub, "eval"):
                _recorrer(sub, var, pasos, profundidad + 1)


def pasos_integral(f, var):
    """Lista de pasos ``{"texto", "latex"}`` que explican la integración."""
    from .calculo import U as U_SUST, _LIMITE_OPS_PASOS, logs_con_valor_absoluto, sustitucion_simple
    from .trig import integral_trigonometrica

    trig = integral_trigonometrica(f, var)
    if trig is not None:
        return [{"texto": t, "latex": l} for t, l in trig["pasos"]]

    sust = sustitucion_simple(f, var)
    if sust is not None:
        u, du, h = sust
        h = h.subs(U_SUST, _U)
        G = logs_con_valor_absoluto(sp.integrate(h, _U), h, _U)
        d = L(var)
        pasos = [
            {"texto": "Sustitución (cambio de variable):",
             "latex": rf"u = {L(u)},\quad du = {L(du)}\,d{d}"},
            {"texto": "La integral queda en términos de u:",
             "latex": rf"\int {L(h)}\,du = {L(G)} + C"},
            {"texto": "Se regresa a la variable original:",
             "latex": rf"{L(G.subs(_U, u))} + C"},
        ]
        return pasos
    pasos = []
    racional = f.is_rational_function(var) and not f.is_polynomial(var)
    if racional:
        try:
            descompuesta = sp.apart(f, var)
            if descompuesta != f and len(sp.Add.make_args(descompuesta)) > 1:
                pasos.append({
                    "texto": "Fracciones parciales:",
                    "latex": f"{L(f)} = {L(descompuesta)}",
                })
                f_pasos = descompuesta
            else:
                f_pasos = f
        except Exception:
            f_pasos = f
    else:
        f_pasos = f
    if not racional and sp.count_ops(f_pasos) <= _LIMITE_OPS_PASOS:
        try:
            _recorrer(integral_steps(f_pasos, var), var, pasos)
        except Exception:
            pass
    # Quitar duplicados conservando el orden
    vistos, unicos = set(), []
    for p in pasos:
        clave = (p["texto"], p["latex"])
        if clave not in vistos:
            vistos.add(clave)
            unicos.append(p)
    return unicos[:8]
