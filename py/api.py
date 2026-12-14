"""Punto de entrada que usa la interfaz web (vía Pyodide).

``ejecutar(operacion, datos_json)`` devuelve un JSON con:
- ``ok``: bool; si es False, ``error`` explica el problema.
- ``titulo``, ``bloques`` (ecuaciones, pasos, avisos, tablas),
  ``resultado_latex`` (para copiar) y opcionalmente ``grafica``.
"""

import json
import math
import re
import traceback

import sympy as sp

from nucleo import calculo, ingenieria
from nucleo.graficas import muestrear, superficie
from nucleo.parser import ErrorEntrada, parsear, parsear_numero
from nucleo.pasos import L, L_primitiva, pasos_integral, reglas_derivada

VARIABLES = ("x", "y", "z", "t")


# ---------------------------------------------------------------------------
# Constructores de bloques
# ---------------------------------------------------------------------------


def ecuacion(latex, etiqueta=""):
    return {"tipo": "ecuacion", "latex": latex, "etiqueta": etiqueta}


def pasos(titulo, items):
    return {"tipo": "pasos", "titulo": titulo, "items": items}


def aviso(nivel, texto):
    return {"tipo": "aviso", "nivel": nivel, "texto": texto}


def paso(texto, latex=""):
    return {"texto": texto, "latex": latex}


def aviso_verificacion(v, que="la derivada del resultado es f"):
    if v == calculo.SIMBOLICA:
        return aviso("ok", f"Verificado: {que} (comprobación simbólica exacta).")
    if v == calculo.NUMERICA:
        return aviso("ok", f"Verificado numéricamente: {que} en puntos de prueba.")
    return aviso("error", "No se pudo verificar el resultado. Revísalo antes de usarlo.")


def _texto(datos, clave, defecto=""):
    v = datos.get(clave, defecto)
    return "" if v is None else str(v).strip()


def _variable_unica(expr, datos=None, clave="variable"):
    pedida = _texto(datos or {}, clave)
    libres = sorted(expr.free_symbols, key=str)
    if pedida:
        if pedida not in VARIABLES:
            raise ErrorEntrada("La variable debe ser x, y, z o t.")
        return sp.Symbol(pedida)
    if not libres:
        raise ErrorEntrada("La expresión no contiene ninguna variable.")
    if len(libres) > 1:
        nombres = ", ".join(map(str, libres))
        raise ErrorEntrada(f"La expresión tiene varias variables ({nombres}). "
                           f"Elige respecto a cuál calcular en «Variable».")
    return libres[0]


def _rango_grafica(puntos, minimo=-10.0, maximo=10.0):
    reales = [float(p) for p in puntos if p is not None and p.is_real and p.is_finite]
    if not reales:
        return minimo, maximo
    a, b = min(reales), max(reales)
    margen = max(2.0, 0.3 * (b - a))
    return a - margen, b + margen


# ---------------------------------------------------------------------------
# Operaciones de cálculo
# ---------------------------------------------------------------------------


def op_vista_previa(datos):
    modo = _texto(datos, "modo")
    texto = _texto(datos, "expr")
    if not texto:
        return {"latex": ""}
    if modo == "sistema":
        partes = [p for p in texto.split(";") if p.strip()]
        return {"latex": r"\begin{cases}" + r"\\".join(L(parsear(p)) for p in partes) + r"\end{cases}"}
    if modo == "lista":
        partes = [p for p in texto.split(";") if p.strip()]
        return {"latex": r";\quad ".join(L(parsear(p)) for p in partes)}
    if modo == "edo":
        return {"latex": L(_leer_edo(texto)[0])}
    return {"latex": L(parsear(texto))}


def op_derivar(datos):
    f = parsear(_texto(datos, "expr"))
    var = _variable_unica(f, datos)
    orden = int(_texto(datos, "orden") or 1)
    if not 1 <= orden <= 10:
        raise ErrorEntrada("El orden debe estar entre 1 y 10.")
    directa = sp.diff(f, var, orden)
    simplificada = sp.simplify(directa)
    # Forma de libro (regla del producto sin factorizar) salvo que simplificar la acorte bastante
    derivada = simplificada if sp.count_ops(simplificada) < 0.7 * sp.count_ops(directa) else directa
    if sp.denom(sp.together(f)).has(var):
        # Cociente: una sola fracción con el denominador factorizado, (x²+6x−1)/(x+3)²
        fraccion = sp.factor(sp.together(directa))
        if sp.count_ops(fraccion) <= sp.count_ops(derivada):
            derivada = fraccion
    parcial = len(f.free_symbols) > 1
    d = r"\partial" if parcial else "d"
    pot = "" if orden == 1 else f"^{{{orden}}}"
    operador = rf"\frac{{{d}{pot}}}{{{d} {L(var)}{pot}}}"
    bloques = [ecuacion(rf"{operador}\left[{L(f)}\right] = {L(derivada)}")]

    items = []
    poli = calculo.pasos_derivada_polinomio(f, var) if orden == 1 else None
    if poli:
        items.append(paso("Regla de la potencia término por término: d/dx(a·xⁿ) = a·n·xⁿ⁻¹"))
        for coef, exp in calculo.terminos_polinomio(f, var):
            items.append(paso("", rf"\frac{{d}}{{d{L(var)}}}\left({L(coef * var ** exp)}\right) = "
                              rf"{L(sp.diff(coef * var ** exp, var))}"))
    else:
        items += [paso(r) for r in reglas_derivada(f, var)]
    if parcial:
        otras = ", ".join(str(s) for s in sorted(f.free_symbols - {var}, key=str))
        items.insert(0, paso(f"Derivada parcial: {otras} se tratan como constantes."))
    if orden > 1:
        intermedias = [sp.simplify(sp.diff(f, var, k)) for k in range(1, orden)]
        for k, dk in enumerate(intermedias, 1):
            items.append(paso(f"Derivada de orden {k}:", L(dk)))
    if items:
        bloques.append(pasos("Procedimiento", items))
    bloques.append(aviso("ok", "Resultado calculado simbólicamente (exacto)."))

    resultado = {"titulo": "Derivada", "bloques": bloques, "resultado_latex": L(derivada)}
    if not parcial and orden <= 3:
        g_f, g_d = muestrear(f, var, -10, 10), muestrear(derivada, var, -10, 10)
        resultado["grafica"] = {"tipo": "2d", "trazas": [
            {"x": g_f["x"], "y": g_f["y"], "nombre": f"f({var})"},
            {"x": g_d["x"], "y": g_d["y"], "nombre": "f" + "'" * orden + f"({var})", "punteada": True},
        ], "rango_y": g_f["rango_y"]}
    return resultado


def op_integrar(datos):
    f = parsear(_texto(datos, "expr"))
    var = _variable_unica(f, datos)
    r = calculo.integral_indefinida(f, var)
    bloques = []
    if not r["elemental"]:
        bloques.append(ecuacion(rf"\int {L(f)}\,d{L(var)}"))
        bloques.append(aviso("advertencia", "Esta función no tiene primitiva elemental (o SymPy no la "
                                            "encontró). Usa «Integral definida» para obtener un valor numérico."))
        return {"titulo": "Integral indefinida", "bloques": bloques, "resultado_latex": ""}

    F = r["primitiva_mostrar"]
    bloques.append(ecuacion(rf"\int {L(f)}\,d{L(var)} = {L_primitiva(F)} + C"))
    bloques.append(aviso_verificacion(r["verificacion"], f"al derivar el resultado se obtiene exactamente f({var})"))
    items = [paso("Técnica(s): " + ", ".join(r["tecnicas"]))]
    poli = calculo.pasos_integral_polinomio(f, var)
    if poli:
        items.append(paso("Regla de la potencia: ∫a·xⁿ dx = a·xⁿ⁺¹/(n+1) + C"))
        for coef, exp in calculo.terminos_polinomio(f, var):
            items.append(paso("", rf"\int {L(coef * var ** exp)}\,d{L(var)} = {L(coef * var ** (exp + 1) / (exp + 1))}"))
    else:
        items += pasos_integral(f, var)
    if len(f.free_symbols) > 1:
        items.insert(0, paso("Las demás variables se tratan como constantes."))
    bloques.append(pasos("Procedimiento", items))
    especiales = [n for n, c in (("erf", sp.erf), ("Si", sp.Si), ("Ci", sp.Ci), ("li", sp.li),
                                  ("Ei", sp.Ei), ("Fresnel", sp.fresnels), ("Fresnel", sp.fresnelc),
                                  ("gamma", sp.uppergamma), ("polilogaritmo", sp.polylog)) if F.has(c)]
    if especiales:
        bloques.append(aviso("info", "El resultado usa funciones especiales (" + ", ".join(dict.fromkeys(especiales)) +
                                     "): no existe una primitiva con funciones elementales."))
    if F != r["primitiva"]:
        bloques.append(aviso("info", "Se escribe ln|u| (con valor absoluto) para que el resultado valga también cuando u < 0."))
    return {"titulo": "Integral indefinida", "bloques": bloques, "resultado_latex": L_primitiva(F) + " + C"}


def op_definida(datos):
    f = parsear(_texto(datos, "expr"))
    var = _variable_unica(f, datos)
    a = parsear_numero(_texto(datos, "a"), "límite inferior")
    b = parsear_numero(_texto(datos, "b"), "límite superior")
    r = calculo.integral_definida(f, var, a, b)
    integral = rf"\int_{{{L(a)}}}^{{{L(b)}}} {L(f)}\,d{L(var)}"
    bloques = []
    if r["valor"] is None or r["decimal"] is None:
        bloques.append(ecuacion(integral))
        bloques.append(aviso("error", r["mensaje"] or "No se pudo calcular la integral."))
        resultado_latex = ""
    else:
        aprox = "" if r["valor"].is_Integer else rf" \approx {r['decimal']:.10g}"
        bloques.append(ecuacion(rf"{integral} = {L(r['valor'])}{aprox}"))
        if r["impropia"]:
            bloques.append(aviso("advertencia", r["mensaje"]))
        items = []
        if r["primitiva"] is not None and not r["impropia"]:
            F = r["primitiva"]
            items.append(paso("Teorema fundamental del cálculo:",
                              rf"\int_a^b f = F(b) - F(a),\quad F({L(var)}) = {L(F)}"))
            items.append(paso("Evaluamos en los límites:",
                              rf"F({L(b)}) - F({L(a)}) = {L(r['valor'])}"))
        if items:
            bloques.append(pasos("Procedimiento", items))
        bloques.append(aviso("ok", "Valor exacto calculado simbólicamente."
                         if not r["valor"].is_Float else "Valor numérico (sin primitiva elemental)."))
        resultado_latex = L(r["valor"])

    salida = {"titulo": "Integral definida", "bloques": bloques, "resultado_latex": resultado_latex}
    if a.is_finite and b.is_finite:
        fa, fb = sorted([float(a), float(b)])
        margen = max(1.0, 0.25 * (fb - fa))
        curva = muestrear(f, var, fa - margen, fb + margen)
        area = muestrear(f, var, fa, fb, 400)
        salida["grafica"] = {"tipo": "2d", "rango_y": curva["rango_y"], "trazas": [
            {"x": area["x"], "y": area["y"], "nombre": "Área", "relleno": True},
            {"x": curva["x"], "y": curva["y"], "nombre": f"f({var})"},
        ]}
    return salida


def op_doble(datos):
    f = parsear(_texto(datos, "expr"))
    x, y = sp.symbols("x y")
    orden = _texto(datos, "orden") or "dydx"
    if orden == "dydx":  # exterior x (números), interior y (pueden depender de x)
        ext, inte = x, y
        a, b = parsear_numero(_texto(datos, "x_a"), "x inicial"), parsear_numero(_texto(datos, "x_b"), "x final")
        g1, g2 = parsear(_texto(datos, "y_a"), ("x",)), parsear(_texto(datos, "y_b"), ("x",))
    else:  # exterior y, interior x (pueden depender de y)
        ext, inte = y, x
        a, b = parsear_numero(_texto(datos, "y_a"), "y inicial"), parsear_numero(_texto(datos, "y_b"), "y final")
        g1, g2 = parsear(_texto(datos, "x_a"), ("y",)), parsear(_texto(datos, "x_b"), ("y",))
    if f.free_symbols - {x, y}:
        raise ErrorEntrada("La integral doble usa solo las variables x e y.")

    interior = sp.simplify(sp.integrate(f, (inte, g1, g2)))
    total = sp.integrate(interior, (ext, a, b))
    numerico = total.has(sp.Integral)
    if numerico:
        total = sp.Integral(f, (inte, g1, g2), (ext, a, b)).evalf(15)
    else:
        total = sp.simplify(total)

    d_int, d_ext = f"d{inte}", f"d{ext}"
    expr = rf"\int_{{{L(a)}}}^{{{L(b)}}}\int_{{{L(g1)}}}^{{{L(g2)}}} {L(f)}\,{d_int}\,{d_ext}"
    finito = total.is_finite is not False and not total.has(sp.oo, -sp.oo, sp.zoo, sp.nan)
    aprox = "" if (total.is_Integer or not finito) else rf" \approx {float(total.evalf()):.10g}"
    bloques = [ecuacion(rf"{expr} = {L(total)}{aprox}")]
    bloques.append(pasos("Procedimiento (integrales iteradas, teorema de Fubini)", [
        paso(f"1. Integral interior respecto a {inte} ({ext} constante):",
             rf"\int_{{{L(g1)}}}^{{{L(g2)}}} {L(f)}\,{d_int} = {L(interior)}"),
        paso(f"2. Integral exterior respecto a {ext}:",
             rf"\int_{{{L(a)}}}^{{{L(b)}}} {L(interior)}\,{d_ext} = {L(total)}"),
    ]))
    if not finito:
        bloques.append(aviso("error", "La integral no es finita en esa región."))
    elif numerico:
        bloques.append(aviso("info", "Sin primitiva elemental: valor aproximado numéricamente."))
    else:
        bloques.append(aviso("ok", "Valor exacto calculado simbólicamente."))

    salida = {"titulo": "Integral doble", "bloques": bloques, "resultado_latex": L(total)}
    try:
        fa, fb = float(a), float(b)
        lim1, lim2 = sp.lambdify(ext, g1), sp.lambdify(ext, g2)
        muestras = [fa + (fb - fa) * k / 20 for k in range(21)]
        valores = [float(lim1(s)) for s in muestras] + [float(lim2(s)) for s in muestras]
        c, d = min(valores), max(valores)
        if orden == "dydx":
            def dentro(px, py):
                return min(lim1(px), lim2(px)) - 1e-9 <= py <= max(lim1(px), lim2(px)) + 1e-9
            malla = superficie(f, x, y, fa, fb, c, d, dentro=dentro)
        else:
            def dentro(px, py):
                return min(lim1(py), lim2(py)) - 1e-9 <= px <= max(lim1(py), lim2(py)) + 1e-9
            malla = superficie(f, x, y, c, d, fa, fb, dentro=dentro)
        salida["grafica"] = {"tipo": "superficie", **malla}
    except (TypeError, ValueError, ZeroDivisionError):
        pass
    return salida


def op_solido(datos):
    f = parsear(_texto(datos, "expr"))
    var = _variable_unica(f, datos)
    texto_g = _texto(datos, "interior")
    g = parsear(texto_g) if texto_g else sp.Integer(0)
    if g.free_symbols - {var}:
        raise ErrorEntrada("La función interior debe usar la misma variable.")
    a = parsear_numero(_texto(datos, "a"), "límite inferior")
    b = parsear_numero(_texto(datos, "b"), "límite superior")
    if not (a.is_finite and b.is_finite):
        raise ErrorEntrada("Los límites del sólido deben ser finitos.")
    r = calculo.integral_definida(f ** 2 - g ** 2, var, a, b)
    if r["valor"] is None or r["decimal"] is None:
        raise ErrorEntrada(r["mensaje"] or "No se pudo calcular el volumen.")
    volumen = sp.simplify(sp.pi * sp.Abs(r["valor"]))
    metodo = "arandelas" if texto_g else "discos"
    integrando = rf"\left[{L(f)}\right]^2" + (rf" - \left[{L(g)}\right]^2" if texto_g else "")
    bloques = [
        ecuacion(rf"V = \pi\int_{{{L(a)}}}^{{{L(b)}}} {integrando}\,d{L(var)} = {L(volumen)} "
                 rf"\approx {float(volumen):.10g}\ \text{{u}}^3"),
        pasos(f"Método de {metodo} (giro alrededor del eje {var})", [
            paso("Cada corte perpendicular al eje es un " + ("anillo" if texto_g else "disco") + " de área:",
                 rf"A({L(var)}) = \pi\left({integrando}\right)"),
            paso("Se integra el área a lo largo del intervalo:",
                 rf"\int_{{{L(a)}}}^{{{L(b)}}} {integrando}\,d{L(var)} = {L(r['valor'])}"),
        ]),
        aviso("ok", "Volumen exacto calculado simbólicamente."),
    ]
    if texto_g:
        bloques.append(aviso("info", "Para arandelas, f debe ser el radio exterior y g el interior en todo el intervalo."))
    fa, fb = sorted([float(a), float(b)])
    exterior = muestrear(f, var, fa, fb, 60)
    interior = muestrear(g, var, fa, fb, 60)
    return {"titulo": "Sólido de revolución", "bloques": bloques, "resultado_latex": L(volumen),
            "grafica": {"tipo": "solido", "x": exterior["x"], "r": exterior["y"],
                        "r_int": interior["y"] if texto_g else None}}


def op_limite(datos):
    f = parsear(_texto(datos, "expr"))
    var = _variable_unica(f, datos)
    p = parsear_numero(_texto(datos, "punto"), "punto")
    lado = _texto(datos, "lado") or "ambos"
    flecha = {"ambos": "", "derecha": "^+", "izquierda": "^-"}[lado]
    if lado == "ambos" and p.is_finite:
        izq, der = sp.limit(f, var, p, "-"), sp.limit(f, var, p, "+")
        valor = izq if izq == der else None
    else:
        valor = sp.limit(f, var, p, {"ambos": "+-", "derecha": "+", "izquierda": "-"}[lado]
                         if p.is_finite else "+-")
        izq = der = None
    expr = rf"\lim_{{{L(var)} \to {L(p)}{flecha}}} {L(f)}"
    bloques = []
    if valor is None:
        bloques.append(ecuacion(rf"{expr}\ \text{{no existe}}"))
        bloques.append(pasos("Límites laterales distintos", [
            paso("Por la izquierda:", rf"\lim_{{{L(var)} \to {L(p)}^-}} {L(f)} = {L(izq)}"),
            paso("Por la derecha:", rf"\lim_{{{L(var)} \to {L(p)}^+}} {L(f)} = {L(der)}"),
        ]))
        return {"titulo": "Límite", "bloques": bloques, "resultado_latex": r"\text{no existe}"}
    bloques.append(ecuacion(rf"{expr} = {L(valor)}"))
    directo = None
    if p.is_finite:
        try:
            directo = f.subs(var, p)
        except Exception:
            directo = None
    if directo is not None and (directo.has(sp.nan, sp.zoo) or directo is sp.nan):
        bloques.append(aviso("info", "Sustituir directamente da una forma indeterminada; el límite se "
                                     "resolvió con métodos de series/L'Hôpital."))
    salida = {"titulo": "Límite", "bloques": bloques, "resultado_latex": L(valor)}
    if p.is_finite and len(f.free_symbols) == 1:
        c = float(p)
        g = muestrear(f, var, c - 5, c + 5)
        salida["grafica"] = {"tipo": "2d", "rango_y": g["rango_y"],
                             "trazas": [{"x": g["x"], "y": g["y"], "nombre": f"f({var})"}],
                             "puntos": [{"x": c, "y": float(valor), "nombre": "límite", "hueco": True}]
                             if valor.is_finite else []}
    return salida


def op_taylor(datos):
    f = parsear(_texto(datos, "expr"))
    var = _variable_unica(f, datos)
    p = parsear_numero(_texto(datos, "punto") or "0", "punto")
    n = int(_texto(datos, "orden") or 5)
    if not 1 <= n <= 15:
        raise ErrorEntrada("El orden debe estar entre 1 y 15.")
    polinomio = sp.series(f, var, p, n + 1).removeO()
    nombre = "Maclaurin" if p == 0 else "Taylor"
    bloques = [
        ecuacion(rf"{L(f)} \approx {L(polinomio)}"),
        pasos(f"Serie de {nombre} de orden {n} alrededor de {var} = {p}", [
            paso("Fórmula:", rf"P_{n}({L(var)}) = \sum_{{k=0}}^{{{n}}} \frac{{f^{{(k)}}({L(p)})}}{{k!}}({L(var - p)})^k"),
        ] + [paso("", rf"\frac{{f^{{({k})}}({L(p)})}}{{{k}!}} = {L(sp.simplify(sp.diff(f, var, k).subs(var, p) / sp.factorial(k)))}")
             for k in range(0, min(n, 6) + 1)]),
    ]
    salida = {"titulo": f"Polinomio de {nombre}", "bloques": bloques, "resultado_latex": L(polinomio)}
    if len(f.free_symbols) == 1 and p.is_finite:
        c = float(p)
        gf, gp = muestrear(f, var, c - 5, c + 5), muestrear(polinomio, var, c - 5, c + 5)
        salida["grafica"] = {"tipo": "2d", "rango_y": gf["rango_y"], "trazas": [
            {"x": gf["x"], "y": gf["y"], "nombre": f"f({var})"},
            {"x": gp["x"], "y": gp["y"], "nombre": f"P{n}({var})", "punteada": True}]}
    return salida


def _raices_numericas(g, var, a=-50.0, b=50.0, n=4000):
    from nucleo.graficas import evaluador
    fn = evaluador(g, [var])
    xs = [a + (b - a) * k / n for k in range(n + 1)]
    ys = [fn(x) for x in xs]
    raices = []
    for x0, x1, y0, y1 in zip(xs, xs[1:], ys, ys[1:]):
        if y0 is None or y1 is None:
            continue
        if y0 == 0 or y0 * y1 < 0:
            try:
                r = sp.nsolve(g, var, (x0 + x1) / 2, tol=1e-20, prec=30)
            except Exception:
                continue
            r = sp.Float(r, 15)
            if x0 - 1e-6 <= r <= x1 + 1e-6 and all(abs(r - q) > 1e-9 for q in raices):
                raices.append(r)
    return raices


def op_ecuacion(datos):
    e = parsear(_texto(datos, "expr"))
    if not isinstance(e, sp.Equality):
        e = sp.Eq(e, 0)
    var = _variable_unica(e, datos)
    g = sp.expand(e.lhs - e.rhs)
    bloques = []
    items = [paso("Se pasa todo a un lado:", rf"{L(g)} = 0")]
    terminos = calculo.terminos_polinomio(g, var)
    if terminos is not None:
        grado = max(ex for _, ex in terminos)
        items.append(paso(f"Polinomio de grado {grado}."))
        if grado >= 2:
            items.append(paso("Factorización:", rf"{L(sp.factor(g))} = 0"))
        if grado == 2:
            a2, b2, c2 = (sp.Poly(g, var).coeff_monomial(var ** k) for k in (2, 1, 0))
            disc = b2 ** 2 - 4 * a2 * c2
            items.append(paso("Fórmula general:", rf"{L(var)} = \frac{{-b \pm \sqrt{{b^2-4ac}}}}{{2a}},"
                                                   rf"\quad b^2 - 4ac = {L(disc)}"))
    numerico = False
    try:
        soluciones = sp.solve(e, var)
    except NotImplementedError:
        soluciones = []
    if not soluciones and terminos is None:
        soluciones = _raices_numericas(g, var)
        numerico = bool(soluciones)

    if terminos is not None and any(s.has(sp.I) and abs(complex(s.evalf()).imag) < 1e-12 for s in soluciones):
        # Caso irreducible: raíces reales escritas con números complejos.
        # La forma trigonométrica las expresa solo con números reales.
        try:
            trig = list(sp.roots(sp.Poly(g, var), trig=True).keys())
            if len(trig) == len(soluciones):
                soluciones = trig
                items.append(paso("Caso irreducible: las raíces son reales y se expresan en forma "
                                  "trigonométrica para evitar números complejos."))
        except Exception:
            pass

    reales, complejas = [], []
    for s in soluciones:
        valor = complex(s.evalf(30))
        (reales if abs(valor.imag) < 1e-12 * max(1, abs(valor.real)) else complejas).append((s, valor))
    lineas = []
    for s, v in reales:
        aprox = "" if (s.is_Integer or s.is_Float) else rf" \approx {v.real:.10g}"
        lineas.append(rf"{L(var)} = {L(s)}{aprox}")
    if lineas:
        bloques.append(ecuacion(r"\begin{gathered}" + r"\\".join(lineas) + r"\end{gathered}"))
    if complejas:
        bloques.append(pasos("Soluciones complejas (no reales)",
                             [paso("", rf"{L(var)} = {L(s)}") for s, _ in complejas]))
    if not soluciones:
        bloques.append(aviso("advertencia", "No se encontraron soluciones (o no se pueden expresar en forma cerrada)."))
    bloques.append(pasos("Procedimiento", items))

    fallidas = [s for s in soluciones if abs(complex(g.subs(var, s).evalf(30))) > 1e-8]
    if numerico:
        bloques.append(aviso("info", "Soluciones numéricas (método de Newton) buscadas en [−50, 50]; "
                                     "puede haber otras fuera de ese intervalo."))
    elif soluciones and not fallidas:
        bloques.append(aviso("ok", "Verificado: cada solución se sustituyó en la ecuación y la cumple."))
    if fallidas:
        bloques.append(aviso("error", "Algunas soluciones no cumplen la ecuación al sustituirlas: revísalas."))
    if e.has(sp.sin, sp.cos, sp.tan) and not numerico:
        bloques.append(aviso("info", "En ecuaciones trigonométricas se muestran soluciones principales; "
                                     "las demás se obtienen sumando múltiplos del periodo."))

    salida = {"titulo": "Ecuación", "bloques": bloques,
              "resultado_latex": ", ".join(rf"{L(var)} = {L(s)}" for s in soluciones)}
    if len(g.free_symbols) == 1:
        a, b = _rango_grafica([sp.Float(v.real) for _, v in reales])
        curva = muestrear(g, var, a, b)
        salida["grafica"] = {"tipo": "2d", "rango_y": curva["rango_y"],
                             "trazas": [{"x": curva["x"], "y": curva["y"], "nombre": "lado izq. − lado der."}],
                             "puntos": [{"x": v.real, "y": 0, "nombre": "raíz"} for _, v in reales]}
    return salida


def op_sistema(datos):
    partes = [p for p in _texto(datos, "expr").split(";") if p.strip()]
    if len(partes) < 2:
        raise ErrorEntrada("Escribe al menos dos ecuaciones separadas por ';'. Ejemplo: 2x + 3y = 12; x - y = 2")
    ecs = []
    for p in partes:
        e = parsear(p)
        ecs.append(e if isinstance(e, sp.Equality) else sp.Eq(e, 0))
    incognitas = sorted(set().union(*(e.free_symbols for e in ecs)), key=str)
    soluciones = sp.solve(ecs, incognitas, dict=True)
    bloques = [ecuacion(r"\begin{cases}" + r"\\".join(L(e) for e in ecs) + r"\end{cases}")]
    lineal = all(sp.Poly(e.lhs - e.rhs, *incognitas).total_degree() <= 1 for e in ecs)
    if not soluciones:
        bloques.append(aviso("error", "El sistema no tiene solución (es inconsistente)."))
        return {"titulo": "Sistema de ecuaciones", "bloques": bloques, "resultado_latex": r"\varnothing"}
    textos = []
    for i, sol in enumerate(soluciones, 1):
        partes_sol = [rf"{L(v)} = {L(sol[v])}" if v in sol else rf"{L(v)}\ \text{{libre}}" for v in incognitas]
        textos.append(r",\; ".join(partes_sol))
    bloques.append(ecuacion(r"\begin{gathered}" + r"\\".join(textos) + r"\end{gathered}"))
    if any(len(sol) < len(incognitas) for sol in soluciones):
        bloques.append(aviso("info", "El sistema tiene infinitas soluciones: las variables libres son parámetros."))
    if lineal:
        A, bvec = sp.linear_eq_to_matrix([e.lhs - e.rhs for e in ecs], incognitas)
        items = [paso("Forma matricial A·x = b:", rf"{L(A)}\,{L(sp.Matrix(incognitas))} = {L(bvec)}")]
        if A.is_square:
            det = A.det()
            items.append(paso("Determinante:", rf"\det A = {L(det)}"))
            if det != 0:
                items.append(paso("Regla de Cramer:", r",\; ".join(
                    rf"{L(v)} = \frac{{{L(_cramer(A, bvec, i))}}}{{{L(det)}}}"
                    for i, v in enumerate(incognitas))))
        bloques.append(pasos("Procedimiento", items))
    ok = all(sp.simplify((e.lhs - e.rhs).subs(sol)) == 0 for sol in soluciones for e in ecs)
    bloques.append(aviso("ok", "Verificado: la solución cumple todas las ecuaciones.") if ok
                   else aviso("advertencia", "No se pudo verificar simbólicamente la solución."))
    return {"titulo": "Sistema de ecuaciones", "bloques": bloques, "resultado_latex": textos[0]}


def _forma_expandida(expr):
    """C1·e^(2x) + C2·e^(3x) + e^x/2 en lugar de (C1·e^x + C2·e^(2x) + 1/2)·e^x."""
    expandida = sp.powsimp(sp.expand(expr))
    return expandida if sp.count_ops(expandida) <= 2 * sp.count_ops(expr) else expr


def _cramer(A, b, i):
    M = A.copy()
    M[:, i] = b
    return M.det()


def _leer_edo(texto):
    x = sp.Symbol("x")
    y = sp.Function("y")(x)
    texto = texto.replace("y'''", "diff(y, x, 3)").replace("y''", "diff(y, x, 2)").replace("y'", "diff(y, x)")
    e = parsear(texto, variables=("x",), locales={"y": y})
    return (e if isinstance(e, sp.Equality) else sp.Eq(e, 0)), x, y


def _leer_condiciones(texto, x, y):
    ics = {}
    if not texto:
        return ics
    for parte in [p for p in re.split(r"[;,]", texto) if p.strip()]:
        m = re.fullmatch(r"\s*y('*)\(([^)]*)\)\s*=\s*(.+?)\s*", parte)
        if not m:
            raise ErrorEntrada(f"Condición '{parte.strip()}' no válida. Usa por ejemplo: y(0)=1, y'(0)=0")
        orden = len(m.group(1))
        x0 = parsear_numero(m.group(2), "punto de la condición")
        valor = parsear_numero(m.group(3), "valor de la condición")
        clave = y.subs(x, x0) if orden == 0 else sp.diff(y, x, orden).subs(x, x0)
        ics[clave] = valor
    return ics


def op_edo(datos):
    eq, x, y = _leer_edo(_texto(datos, "expr"))
    ics = _leer_condiciones(_texto(datos, "condiciones"), x, y)
    orden = sp.ode_order(eq, y)
    if orden == 0:
        raise ErrorEntrada("No aparece ninguna derivada de y. Escribe por ejemplo y'' + 4y = 0.")
    try:
        clasificacion = sp.classify_ode(eq, y)
    except Exception:
        clasificacion = ()
    sol = sp.dsolve(eq, y, ics=ics or None)
    sols = sol if isinstance(sol, list) else [sol]
    sols = [sp.Eq(s.lhs, _forma_expandida(s.rhs)) if isinstance(s, sp.Equality) else s for s in sols]
    bloques = [ecuacion(L(eq), "Ecuación"),
               ecuacion(r"\begin{gathered}" + r"\\".join(L(s) for s in sols) + r"\end{gathered}",
                        "Solución particular" if ics else "Solución general")]
    nombres = {
        "separable": "Variables separables", "1st_linear": "Lineal de primer orden (factor integrante)",
        "Bernoulli": "Bernoulli", "1st_exact": "Exacta",
        "nth_linear_constant_coeff_homogeneous": "Lineal homogénea de coeficientes constantes (ecuación característica)",
        "nth_linear_constant_coeff_undetermined_coefficients": "Coeficientes indeterminados",
        "nth_linear_constant_coeff_variation_of_parameters": "Variación de parámetros",
        "nth_linear_euler_eq_homogeneous": "Ecuación de Cauchy-Euler",
        "1st_homogeneous_coeff_best": "Homogénea de primer orden",
    }
    tipos = [nombres[c] for c in clasificacion if c in nombres]
    items = [paso(f"Ecuación diferencial de orden {orden}.")]
    if tipos:
        items.append(paso("Clasificación / método: " + "; ".join(dict.fromkeys(tipos))))
    if "nth_linear_constant_coeff_homogeneous" in clasificacion:
        r = sp.Symbol("r")
        caracteristica = eq.lhs - eq.rhs
        for k in range(orden, 0, -1):
            caracteristica = caracteristica.subs(sp.Derivative(y, (x, k)), r ** k)
        coef = sp.Poly(caracteristica.subs(y, 1), r)
        items.append(paso("Ecuación característica:", rf"{L(coef.as_expr())} = 0,\quad r = {L(sp.solve(coef.as_expr(), r))}"))
    if ics:
        items.append(paso("Condiciones iniciales:", r",\; ".join(rf"{L(k)} = {L(v)}" for k, v in ics.items())))
    bloques.append(pasos("Procedimiento", items))
    verificada = all(sp.checkodesol(eq, s)[0] for s in sols)
    bloques.append(aviso("ok", "Verificado: la solución satisface la ecuación (checkodesol).") if verificada
                   else aviso("advertencia", "No se pudo verificar la solución automáticamente."))
    salida = {"titulo": "Ecuación diferencial", "bloques": bloques, "resultado_latex": L(sols[0])}
    if ics and len(sols) == 1 and not sols[0].rhs.free_symbols - {x}:
        centro = float(next(iter(ics)).args[0]) if next(iter(ics)).args else 0.0
        g = muestrear(sols[0].rhs, x, centro - 5, centro + 5)
        salida["grafica"] = {"tipo": "2d", "rango_y": g["rango_y"],
                             "trazas": [{"x": g["x"], "y": g["y"], "nombre": "y(x)"}]}
    return salida


def op_evaluar(datos):
    e = parsear(_texto(datos, "expr"), variables=())
    digitos = int(_texto(datos, "digitos") or 15)
    if not 1 <= digitos <= 100:
        raise ErrorEntrada("Los dígitos deben estar entre 1 y 100.")
    exacto = sp.simplify(e)
    bloques = [ecuacion(rf"{L(e)} = {L(exacto)}")]
    if not exacto.is_Integer:
        bloques.append(ecuacion(rf"\approx {L(exacto.evalf(digitos))}", f"{digitos} dígitos significativos"))
    return {"titulo": "Evaluación", "bloques": bloques, "resultado_latex": L(exacto)}


def _decimal(valor, digitos=15):
    """Texto decimal sin ceros sobrantes: 0.500000 -> 0.5."""
    v = sp.N(valor, digitos)
    texto = L(v)
    if v.is_real and "." in texto and "e" not in texto.lower() and "\\cdot" not in texto:
        texto = texto.rstrip("0").rstrip(".")
    return texto


def op_aritmetica(datos):
    """Calculadora numérica: resultado exacto (fracciones y radicales) y decimal."""
    texto = _texto(datos, "expr")
    con_variables = ("La calculadora trabaja con números. Para expresiones con x usa Derivadas, "
                     "Integrales, Ecuaciones o Graficar.")
    try:
        e = parsear(texto, variables=())
    except ErrorEntrada as error:
        if "Nombre no reconocido: '" in str(error) and re.search(r"(?<![A-Za-z])[xyzt](?![A-Za-z(])", texto):
            raise ErrorEntrada(con_variables) from None
        raise
    if isinstance(e, (sp.Equality, sp.logic.boolalg.BooleanAtom)):
        raise ErrorEntrada("La calculadora no resuelve ecuaciones: usa la herramienta «Ecuaciones».")
    if e.free_symbols:
        raise ErrorEntrada(con_variables)
    # 0.1 + 0.2 se calcula como 1/10 + 2/10 (exacto), no con el error del punto flotante
    e = e.xreplace({f: sp.Rational(str(f)) for f in e.atoms(sp.Float)})
    exacto = sp.simplify(e)
    if exacto.has(sp.zoo, sp.nan, sp.oo, -sp.oo):
        raise ErrorEntrada("Operación no definida: revisa si hay una división entre cero.")
    operacion = re.sub(r"\s+", " ", texto).replace("*", "×").replace("/", "÷").replace("-", "−")
    bloques = [ecuacion(rf"= {L(exacto)}", f"{operacion}")]
    if not exacto.is_Integer:
        bloques.append(ecuacion(rf"\approx {_decimal(exacto)}", "Valor decimal (15 cifras significativas)"))
    if exacto.is_real is False:
        bloques.append(aviso("info", "El resultado es un número complejo (i = √−1)."))
    return {"titulo": "Resultado", "bloques": bloques, "resultado_latex": L(exacto)}


def op_graficar(datos):
    textos = [t for t in _texto(datos, "expr").split(";") if t.strip()]
    if not textos:
        raise ErrorEntrada("Escribe al menos una función.")
    a = float(parsear_numero(_texto(datos, "xmin") or "-10", "x mínimo"))
    b = float(parsear_numero(_texto(datos, "xmax") or "10", "x máximo"))
    if not a < b:
        raise ErrorEntrada("x mínimo debe ser menor que x máximo.")
    trazas, rangos, latex = [], [], []
    for t in textos[:6]:
        f = parsear(t)
        var = _variable_unica(f)
        g = muestrear(f, var, a, b, 1200)
        trazas.append({"x": g["x"], "y": g["y"], "nombre": sp.sstr(f)})
        latex.append(rf"y = {L(f)}")
        if g["rango_y"]:
            rangos.append(g["rango_y"])
    rango = [min(r[0] for r in rangos), max(r[1] for r in rangos)] if rangos else None
    return {"titulo": "Gráfica", "bloques": [ecuacion(r",\quad ".join(latex))],
            "resultado_latex": r",\quad ".join(latex),
            "grafica": {"tipo": "2d", "trazas": trazas, "rango_y": rango}}


def op_comparar(datos):
    F1, F2 = parsear(_texto(datos, "f1")), parsear(_texto(datos, "f2"))
    var = _variable_unica(F1 + F2 if (F1 + F2).free_symbols else F1, datos)
    r = calculo.comparar_primitivas(F1, F2, var)
    bloques = [ecuacion(rf"F_1 = {L(F1)},\qquad F_2 = {L(F2)}")]
    if r["equivalentes"]:
        bloques.append(aviso("ok", "Las dos primitivas son correctas a la vez: tienen la misma derivada."))
        if r["constante"] is not None and r["constante"] != 0:
            bloques.append(ecuacion(rf"F_1 - F_2 = {L(r['constante'])}", "Difieren solo en una constante (se absorbe en C)"))
        elif r["constante"] is None:
            bloques.append(aviso("info", "Difieren en una constante por tramos (por ejemplo ln|x| frente a ln x)."))
        if r["verificacion"] == calculo.NUMERICA:
            bloques.append(aviso("info", "Comprobado numéricamente en puntos de prueba."))
    else:
        dif = sp.simplify(sp.diff(F1 - F2, var))
        bloques.append(aviso("error", "No son equivalentes: sus derivadas son distintas."))
        bloques.append(ecuacion(rf"\frac{{d}}{{d{L(var)}}}(F_1 - F_2) = {L(dif)}"))
    return {"titulo": "Comparar primitivas", "bloques": bloques, "resultado_latex": ""}


def op_modulos(datos):
    return {"modulos": ingenieria.lista_modulos()}


def op_modulo(datos):
    salida = ingenieria.ejecutar_modulo(_texto(datos, "id"), datos.get("valores") or {})
    bloques = [ecuacion(f) for f in salida["formulas"]]
    bloques.append({"tipo": "tabla", "filas": salida["resultados"]})
    bloques += [aviso("info", a) for a in salida["avisos"]]
    return {"titulo": salida["titulo"], "bloques": bloques, "resultado_latex": ""}


OPERACIONES = {
    "vista_previa": op_vista_previa, "derivar": op_derivar, "integrar": op_integrar,
    "definida": op_definida, "doble": op_doble, "solido": op_solido, "limite": op_limite,
    "taylor": op_taylor, "ecuacion": op_ecuacion, "sistema": op_sistema, "edo": op_edo,
    "evaluar": op_evaluar, "aritmetica": op_aritmetica, "graficar": op_graficar, "comparar": op_comparar,
    "modulos": op_modulos, "modulo": op_modulo,
}


def _json_seguro(obj):
    """NaN/Infinity no son JSON válido: se convierten en null."""
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {k: _json_seguro(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_seguro(v) for v in obj]
    if isinstance(obj, sp.Basic):
        return float(obj) if obj.is_number and obj.is_real else str(obj)
    return obj


def ejecutar(operacion, datos_json="{}"):
    try:
        datos = json.loads(datos_json) if isinstance(datos_json, str) else dict(datos_json)
        if operacion not in OPERACIONES:
            raise ErrorEntrada(f"Operación desconocida: {operacion}")
        resultado = OPERACIONES[operacion](datos)
        resultado["ok"] = True
    except (ErrorEntrada, ValueError, ZeroDivisionError) as e:
        resultado = {"ok": False, "error": str(e)}
    except NotImplementedError as e:
        resultado = {"ok": False, "error": f"SymPy no sabe resolver este caso todavía. ({e})"}
    except Exception as e:  # error inesperado: se informa sin ocultarlo
        resultado = {"ok": False, "error": f"Error inesperado: {type(e).__name__}: {e}",
                     "detalle": traceback.format_exc(limit=3)}
    return json.dumps(_json_seguro(resultado), ensure_ascii=False)
