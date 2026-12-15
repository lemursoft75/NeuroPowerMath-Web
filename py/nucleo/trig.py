"""Integrales trigonométricas resueltas como en los libros de cálculo.

SymPy integra bien funciones como (2 cot x − 3 sen² x)/sen x, pero escribe el
resultado con 1/sen x y no explica cómo lo obtuvo. Aquí se sigue el método de
clase (por ejemplo, Leithold, sección 4.1):

1. Se escribe todo con sen y cos, se separa la fracción en términos y cada
   término se reconoce como una forma básica (sen x, sec² x, csc x cot x, …)
   usando las identidades fundamentales.
2. Se integra término a término con las fórmulas inmediatas.

Solo se usa cuando TODOS los términos son formas de la tabla con el mismo
argumento lineal (a·x + b); en otro caso se devuelve None y se usa SymPy.
"""

import sympy as sp

# Exponentes (de sen, de cos) -> (forma de libro, primitiva, identidad usada o "")
# u es el argumento; las primitivas son para argumento u = x (se divide entre a después).
_U = sp.Symbol("u")
_TABLA = {
    (0, 0): (sp.Integer(1), _U, ""),
    (1, 0): (sp.sin(_U), -sp.cos(_U), ""),
    (0, 1): (sp.cos(_U), sp.sin(_U), ""),
    (0, -2): (sp.sec(_U) ** 2, sp.tan(_U), r"\sec^{2} u = \frac{1}{\cos^{2} u}"),
    (-2, 0): (sp.csc(_U) ** 2, -sp.cot(_U), r"\csc^{2} u = \frac{1}{\sin^{2} u}"),
    (1, -2): (sp.sec(_U) * sp.tan(_U), sp.sec(_U), r"\frac{\sin u}{\cos^{2} u} = \sec u \tan u"),
    (-2, 1): (sp.csc(_U) * sp.cot(_U), -sp.csc(_U), r"\frac{\cos u}{\sin^{2} u} = \csc u \cot u"),
    (1, -1): (sp.tan(_U), sp.log(sp.sec(_U)), r"\tan u = \frac{\sin u}{\cos u}"),
    (-1, 1): (sp.cot(_U), sp.log(sp.sin(_U)), r"\cot u = \frac{\cos u}{\sin u}"),
    (0, -1): (sp.sec(_U), sp.log(sp.sec(_U) + sp.tan(_U)), r"\sec u = \frac{1}{\cos u}"),
    (-1, 0): (sp.csc(_U), sp.log(sp.csc(_U) - sp.cot(_U)), r"\csc u = \frac{1}{\sin u}"),
    (2, -2): (sp.tan(_U) ** 2, sp.tan(_U) - _U, r"\tan^{2} u = \sec^{2} u - 1"),
    (-2, 2): (sp.cot(_U) ** 2, -sp.cot(_U) - _U, r"\cot^{2} u = \csc^{2} u - 1"),
}
_A_SEN_COS = {
    sp.tan: lambda a: sp.sin(a) / sp.cos(a),
    sp.cot: lambda a: sp.cos(a) / sp.sin(a),
    sp.sec: lambda a: 1 / sp.cos(a),
    sp.csc: lambda a: 1 / sp.sin(a),
}


def _sen_cos(f):
    return f.replace(lambda e: e.func in _A_SEN_COS, lambda e: _A_SEN_COS[e.func](e.args[0]))


def _termino(t, var):
    """t = c · sen(arg)^p · cos(arg)^q -> (c, (p, q), arg) o None."""
    c, resto = t.as_independent(var, as_Add=False)
    p = q = 0
    arg = None
    for factor in sp.Mul.make_args(resto):
        if factor == 1:
            continue
        base, exp = factor.as_base_exp()
        if not exp.is_Integer or base.func not in (sp.sin, sp.cos):
            return None
        if arg is None:
            arg = base.args[0]
        elif base.args[0] != arg:
            return None
        if base.func is sp.sin:
            p += int(exp)
        else:
            q += int(exp)
    if (p, q) not in _TABLA:
        return None
    return c, (p, q), arg


def integral_trigonometrica(f, var):
    """Primitiva y pasos de libro, o None si f no es una suma de formas básicas.

    Devuelve ``{"primitiva", "pasos", "identidades"}``; ``pasos`` es una lista de
    ``(texto, latex)`` y la primitiva usa sec, csc y cot como los libros.
    """
    if not f.has(sp.sin, sp.cos, sp.tan, sp.cot, sp.sec, sp.csc):
        return None
    terminos = []
    arg_comun = None
    for t in sp.Add.make_args(sp.expand(sp.powsimp(_sen_cos(f)))):
        r = _termino(sp.powsimp(t), var)
        if r is None:
            return None
        c, clave, arg = r
        if arg is not None:
            if arg_comun is None:
                arg_comun = arg
            elif arg != arg_comun:
                return None
        terminos.append((c, clave))
    if arg_comun is None:
        return None
    a = sp.diff(arg_comun, var)
    if a == 0 or a.has(var):  # solo argumentos lineales a·x + b
        return None
    # Se juntan los términos con la misma forma (p. ej. dos constantes)
    agrupados = {}
    for c, clave in terminos:
        agrupados[clave] = agrupados.get(clave, 0) + c
    agrupados = {k: sp.nsimplify(v) if v.is_Float else v for k, v in agrupados.items() if v != 0}
    if not agrupados or all(k == (0, 0) for k in agrupados):
        return None

    u = arg_comun
    formas, integrales, resultados, identidades = [], [], [], []
    F = sp.Integer(0)
    for clave, c in agrupados.items():
        forma, primitiva, identidad = _TABLA[clave]
        g = forma.subs(_U, u)
        G = primitiva.subs(_U, u) / a
        formas.append(c * g)
        integrales.append((c, g))
        resultados.append((c, G))
        F += c * G
        if identidad:
            identidades.append(identidad)

    d = rf"\,d{sp.latex(var)}"
    from .pasos import L

    def suma(partes):
        texto = ""
        for i, p in enumerate(partes):
            p = p.strip()
            if i and not p.startswith("-"):
                texto += " + "
            elif i:
                texto += " - "
                p = p[1:].strip()
            texto += p
        return texto

    pasos = []
    reescrita = sp.Add(*formas)
    if sp.srepr(reescrita) != sp.srepr(f):
        pasos.append(("Se separa en términos y se escribe con las identidades fundamentales:",
                      rf"{L(f)} = {suma([L(t) for t in formas])}"))
    def con_integral(c, g):
        signo, k = ("-", -c) if c.could_extract_minus_sign() else ("", c)
        return signo + ("" if k == 1 else L(k)) + r"\int " + ("" if g == 1 else L(g)) + d

    def con_abs(G):  # en pantalla, ln|u| como en los libros
        return G.replace(sp.log, lambda arg: sp.log(sp.Abs(arg)))

    if len(integrales) > 1:
        pasos.append(("Se integra término a término:", suma([con_integral(c, g) for c, g in integrales])))
    for (c, g), (_, G), clave in zip(integrales, resultados, agrupados):
        integrando = "" if g == 1 else L(g)
        if clave in ((2, -2), (-2, 2)):  # tan² = sec² − 1 y cot² = csc² − 1
            otra = (sp.sec(u) ** 2 if clave == (2, -2) else sp.csc(u) ** 2) - 1
            pasos.append(("Con la identidad pitagórica:",
                          rf"\int {integrando}{d} = \int \left({L(otra)}\right){d} = {L(con_abs(G))}"))
        else:
            pasos.append(("Fórmula inmediata:", rf"\int {integrando}{d} = {L(con_abs(G))}"))
    pasos.append(("Resultado:", rf"{L(con_abs(F))} + C"))
    return {"primitiva": F, "pasos": pasos, "identidades": identidades}
