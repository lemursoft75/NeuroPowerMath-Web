"""Lectura segura de expresiones matemáticas escritas por el usuario.

`sympy.sympify` usa `eval` internamente: un texto como
``__import__('os').system('...')`` se ejecuta como código Python. Aquí se
revisa cada token contra una lista blanca ANTES de que SymPy lo evalúe, de
modo que solo se aceptan números, operadores, paréntesis y nombres
matemáticos conocidos.

También acepta notación de cuaderno: ``2x``, ``x^2``, ``sen(x)``, ``ln(x)``,
``√x``, ``π``, ``e^x`` y ecuaciones con ``=``.
"""

import io
import keyword
import re
import tokenize

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    function_exponentiation,
    implicit_application,
    implicit_multiplication,
    parse_expr,
    standard_transformations,
)


class ErrorEntrada(ValueError):
    """La expresión no se puede interpretar o contiene algo no permitido."""


def _log10(arg):
    return sp.log(arg, 10)


def _raiz_cubica_real(arg):
    # sp.cbrt da la raíz principal (compleja para negativos); en cálculo real
    # se espera cbrt(-8) = -2.
    return sp.real_root(arg, 3)


# Nombres permitidos -> objeto de SymPy. Cualquier otro nombre se rechaza.
FUNCIONES = {
    # Trigonométricas (con alias en español)
    "sin": sp.sin, "sen": sp.sin, "cos": sp.cos, "tan": sp.tan, "tg": sp.tan,
    "cot": sp.cot, "sec": sp.sec, "csc": sp.csc, "cosec": sp.csc,
    "asin": sp.asin, "arcsin": sp.asin, "arcsen": sp.asin,
    "acos": sp.acos, "arccos": sp.acos,
    "atan": sp.atan, "arctan": sp.atan, "arctg": sp.atan,
    # Hiperbólicas
    "sinh": sp.sinh, "senh": sp.sinh, "cosh": sp.cosh, "tanh": sp.tanh,
    "asinh": sp.asinh, "acosh": sp.acosh, "atanh": sp.atanh,
    # Exponencial y logaritmos: log y ln son el logaritmo NATURAL
    "exp": sp.exp, "log": sp.log, "ln": sp.log, "log10": _log10,
    # Otras
    "sqrt": sp.sqrt, "raiz": sp.sqrt, "cbrt": _raiz_cubica_real, "root": sp.root,
    "abs": sp.Abs, "Abs": sp.Abs, "sign": sp.sign,
    "factorial": sp.factorial, "floor": sp.floor, "ceiling": sp.ceiling,
    # Ecuaciones y derivadas (usadas en ecuaciones y ecuaciones diferenciales)
    "Eq": sp.Eq, "diff": sp.diff, "Derivative": sp.Derivative,
}

CONSTANTES = {
    "pi": sp.pi, "E": sp.E, "e": sp.E, "I": sp.I, "i": sp.I, "oo": sp.oo, "inf": sp.oo,
}

VARIABLES_POR_DEFECTO = ("x", "y", "z", "t")

# Operadores permitidos. Se excluyen '.', '[', '{', ':', '@', etc. para
# impedir acceso a atributos, listas, lambdas o decoradores.
OPERADORES = {"+", "-", "*", "/", "**", "^", "(", ")", ",", "=="}

# Reemplazos de notación habitual de pizarrón.
REEMPLAZOS = (
    ("π", " pi "), ("÷", "/"), ("×", "*"), ("·", "*"),
    ("−", "-"), ("²", "^2"), ("³", "^3"), ("∞", "oo"),
)

_TRANSFORMACIONES = standard_transformations + (
    convert_xor,
    implicit_multiplication,
    implicit_application,
    function_exponentiation,
)


def _normalizar(texto):
    if texto is None:
        raise ErrorEntrada("No se ingresó ninguna expresión.")
    texto = str(texto).strip()
    if not texto:
        raise ErrorEntrada("No se ingresó ninguna expresión.")
    if len(texto) > 500:
        raise ErrorEntrada("La expresión es demasiado larga (máximo 500 caracteres).")
    # √2·√8 -> sqrt(2)*sqrt(8): la raíz abarca solo el número o la variable que sigue
    texto = re.sub(r"√\s*(\d+(?:\.\d+)?|[A-Za-zπ](?![\w(]))", r" sqrt(\1)", texto)
    texto = texto.replace("√", " sqrt ")
    for viejo, nuevo in REEMPLAZOS:
        texto = texto.replace(viejo, nuevo)
    if "|" in texto:
        texto = _barras_a_abs(texto)
    return texto


def _barras_a_abs(texto):
    """|x| -> Abs(x). Una barra abre si va al inicio, tras un operador o '('."""
    salida, abiertas = [], 0
    for i, c in enumerate(texto):
        if c != "|":
            salida.append(c)
            continue
        previo = "".join(salida).rstrip()[-1:] if salida else ""
        abre = previo in ("", "(", "+", "-", "*", "/", "^", ",", "=") or abiertas == 0
        if abre:
            salida.append(" Abs(")
            abiertas += 1
        else:
            salida.append(")")
            abiertas -= 1
    if abiertas != 0:
        raise ErrorEntrada("Las barras de valor absoluto |...| no están balanceadas.")
    return "".join(salida)


def _validar_tokens(texto, permitidos):
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(texto).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError) as e:
        raise ErrorEntrada(f"Expresión mal formada: {e}") from None

    for tok in tokens:
        tipo, valor = tok.type, tok.string
        if tipo in (tokenize.NEWLINE, tokenize.NL, tokenize.ENDMARKER,
                    tokenize.INDENT, tokenize.DEDENT):
            continue
        if tipo == tokenize.NUMBER:
            if valor.lower().endswith("j"):
                raise ErrorEntrada("Usa I para la unidad imaginaria (por ejemplo 3*I).")
            continue
        if tipo == tokenize.NAME:
            if keyword.iskeyword(valor) or valor.startswith("_") or valor not in permitidos:
                raise ErrorEntrada(
                    f"Nombre no reconocido: '{valor}'. Usa variables como x, y y "
                    f"funciones como sin, cos, exp, ln, sqrt. Escribe x*y en lugar de xy."
                )
            continue
        if tipo == tokenize.OP and valor in OPERADORES:
            continue
        raise ErrorEntrada(f"Símbolo no permitido: '{valor}'.")


def parsear(texto, variables=VARIABLES_POR_DEFECTO, locales=None):
    """Convierte texto en una expresión de SymPy de forma segura.

    - ``variables``: nombres que se crean como símbolos.
    - ``locales``: nombres extra -> objetos (p. ej. ``{"y": Function("y")(x)}``).
    - Un único ``=`` se interpreta como ecuación: ``x^2 - 4 = 0`` -> ``Eq(x**2 - 4, 0)``.
    """
    texto = _normalizar(texto)

    tabla = {}
    tabla.update(FUNCIONES)
    tabla.update(CONSTANTES)
    for nombre in variables:
        tabla[nombre] = sp.Symbol(nombre)
    if locales:
        tabla.update(locales)

    # Ecuación con un solo '=' (sin confundir con '==', '<=' o '>=').
    partes = _dividir_igual(texto)
    if len(partes) == 2:
        izq, der = (_parsear_lado(p, tabla) for p in partes)
        return sp.Eq(izq, der)
    return _parsear_lado(texto, tabla)


def _dividir_igual(texto):
    posiciones = [
        i for i, c in enumerate(texto)
        if c == "=" and (i == 0 or texto[i - 1] not in "=<>!")
        and (i + 1 == len(texto) or texto[i + 1] != "=")
    ]
    if not posiciones:
        return [texto]
    if len(posiciones) > 1:
        raise ErrorEntrada("La ecuación tiene más de un signo '='.")
    i = posiciones[0]
    izq, der = texto[:i].strip(), texto[i + 1:].strip()
    if not izq or not der:
        raise ErrorEntrada("Falta un lado de la ecuación.")
    return [izq, der]


def _parsear_lado(texto, tabla):
    _validar_tokens(texto, set(tabla))
    # Las transformaciones generan llamadas a Integer, Float, Symbol, etc.;
    # se ofrecen solo esas en el espacio global (sin builtins).
    globales = {
        "__builtins__": {},
        "Integer": sp.Integer, "Float": sp.Float, "Rational": sp.Rational,
        "Symbol": sp.Symbol, "Function": sp.Function,
    }
    try:
        expr = parse_expr(texto, local_dict=dict(tabla), global_dict=globales,
                          transformations=_TRANSFORMACIONES, evaluate=True)
    except ErrorEntrada:
        raise
    except Exception as e:  # SyntaxError, TypeError, etc.
        raise ErrorEntrada(f"No se pudo interpretar '{texto}': {e}") from None
    if not isinstance(expr, (sp.Basic, int, float)):
        raise ErrorEntrada(f"'{texto}' no es una expresión matemática.")
    return sp.sympify(expr) if not isinstance(expr, sp.Basic) else expr


def parsear_numero(texto, nombre="valor"):
    """Lee un límite o constante (admite pi, sqrt(2), 1/3...) conservando el valor exacto."""
    expr = parsear(texto, variables=())
    if expr.free_symbols:
        raise ErrorEntrada(f"El {nombre} debe ser un número, no contener variables.")
    if expr.has(sp.I) or expr.is_extended_real is False:
        raise ErrorEntrada(f"El {nombre} debe ser un número real (se admite oo para infinito).")
    return expr
