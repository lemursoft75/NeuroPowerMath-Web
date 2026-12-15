"""Cálculo diferencial e integral con pasos correctos y verificación honesta."""

import dataclasses
import random

import sympy as sp
from sympy.calculus.util import continuous_domain
from sympy.integrals.manualintegrate import integral_steps

from .trig import integral_trigonometrica

# ---------------------------------------------------------------------------
# Polinomios: pasos término por término
# ---------------------------------------------------------------------------


def terminos_polinomio(expr, var):
    """Devuelve [(coeficiente, exponente), ...] de mayor a menor grado.

    ``Poly.terms()`` entrega ``((exponente,), coeficiente)``; aquí se devuelve
    en el orden natural (coeficiente, exponente). Devuelve ``None`` si la
    expresión no es un polinomio en ``var``.
    """
    try:
        poly = sp.Poly(expr, var)
    except sp.PolynomialError:
        return None
    if poly.free_symbols - {var}:
        return None
    return [(coef, monomio[0]) for monomio, coef in poly.terms()]


def _monomio(coef, exp, var):
    return sp.sstr(coef * var ** exp)


def pasos_derivada_polinomio(expr, var):
    """Regla de la potencia d/dx(a·xⁿ) = a·n·xⁿ⁻¹ aplicada a cada término."""
    terminos = terminos_polinomio(expr, var)
    if terminos is None:
        return None
    pasos = []
    for coef, exp in terminos:
        resultado = sp.diff(coef * var ** exp, var)
        pasos.append(f"d/d{var}({_monomio(coef, exp, var)}) = {sp.sstr(resultado)}")
    return pasos


def pasos_integral_polinomio(expr, var):
    """Regla de la potencia ∫a·xⁿ dx = a·xⁿ⁺¹/(n+1) aplicada a cada término."""
    terminos = terminos_polinomio(expr, var)
    if terminos is None:
        return None
    pasos = []
    for coef, exp in terminos:
        resultado = coef * var ** (exp + 1) / (exp + 1)
        pasos.append(f"∫ {_monomio(coef, exp, var)} d{var} = {sp.sstr(resultado)}")
    return pasos


# ---------------------------------------------------------------------------
# Técnicas de integración (detectadas con el motor de pasos de SymPy)
# ---------------------------------------------------------------------------

_NOMBRES_TECNICAS = {
    "URule": "Sustitución (cambio de variable u)",
    "PartsRule": "Integración por partes",
    "CyclicPartsRule": "Integración por partes (cíclica)",
    "TrigSubstitutionRule": "Sustitución trigonométrica",
    "SqrtQuadraticRule": "Raíz de cuadrática (sustitución trigonométrica)",
    "ArctanRule": "Fórmula de arcotangente",
    "ArcsinRule": "Fórmula de arcoseno",
    "ReciprocalRule": "Fórmula ∫du/u = ln|u|",
    "TrigRule": "Integrales trigonométricas directas",
    "ExpRule": "Integral de exponencial",
    "PowerRule": "Regla de la potencia",
    "ErfRule": "Función error (sin primitiva elemental)",
    "DontKnowRule": "Sin método elemental conocido",
}


def _recorrer_reglas(regla, acumuladas):
    nombre = type(regla).__name__
    if nombre not in acumuladas:
        acumuladas.append(nombre)
    if nombre == "AlternativeRule":
        # SymPy usa la primera alternativa; recorrer todas sobrestimaría.
        alternativas = getattr(regla, "alternatives", [])
        if alternativas:
            _recorrer_reglas(alternativas[0], acumuladas)
        return
    if not dataclasses.is_dataclass(regla):
        return
    for campo in dataclasses.fields(regla):
        valor = getattr(regla, campo.name)
        for sub in valor if isinstance(valor, (list, tuple)) else [valor]:
            if dataclasses.is_dataclass(sub) and hasattr(sub, "eval"):
                _recorrer_reglas(sub, acumuladas)


def _regla_principal(regla):
    """Primera regla "de verdad", saltando constantes y alternativas."""
    while type(regla).__name__ in ("ConstantTimesRule", "AlternativeRule"):
        if type(regla).__name__ == "AlternativeRule":
            regla = regla.alternatives[0]
        else:
            regla = regla.substep
    return type(regla).__name__


# ---------------------------------------------------------------------------
# Sustitución u = g(x): detector rápido, como lo haría una persona
# ---------------------------------------------------------------------------

U = sp.Dummy("u")

# integral_steps de SymPy puede tardar decenas de segundos en funciones
# racionales de grado alto (explora muchas alternativas); por encima de este
# tamaño no se usa.
_LIMITE_OPS_PASOS = 30


def _candidatos_u(f, var):
    candidatos = []
    for e in sp.preorder_traversal(f):
        if e.is_Pow and e.base.has(var):
            if e.base != var and not e.base.is_Symbol:
                candidatos.append(e.base)
            if e.exp.has(var):
                candidatos.append(e.exp)
        elif isinstance(e, sp.Function) and e.args and e.args[0].has(var):
            if e.args[0] != var:
                candidatos.append(e.args[0])
            candidatos.append(e)
    unicos = list(dict.fromkeys(candidatos))
    return sorted(unicos, key=sp.count_ops)


def sustitucion_simple(f, var):
    """Busca u = g(x) tal que f(x) dx = h(u) du. Devuelve (u, du/dx, h(u)) o None.

    Se descartan las sustituciones triviales (∫du con u = sen x, eˣ...),
    porque esas integrales son directas.
    """
    if f.is_polynomial(var):
        return None
    # tan, cot, sec y csc en términos de seno y coseno (∫tan x dx usa u = cos x)
    f = f.replace(sp.tan, lambda a: sp.sin(a) / sp.cos(a)).replace(sp.cot, lambda a: sp.cos(a) / sp.sin(a)) \
         .replace(sp.sec, lambda a: 1 / sp.cos(a)).replace(sp.csc, lambda a: 1 / sp.sin(a))
    for u in _candidatos_u(f, var):
        du = sp.diff(u, var)
        if du == 0:
            continue
        h = None
        # 1) Sustituir primero y luego dividir entre du (conserva (1−8x³)⁴ sin expandir)
        # 2) Simplificar el cociente y luego sustituir
        for intento in (lambda: sp.simplify(f.subs(u, U) / du),
                        lambda: sp.cancel(sp.together(f / du)).subs(u, U)):
            try:
                candidato = intento()
            except Exception:
                continue
            if not candidato.has(var):
                h = candidato
                break
        if h is None:
            continue
        if not h.has(U) and isinstance(u, sp.Function) and u.args[0] == var:
            continue  # ∫du con u = sen(x), eˣ, ln x: integral directa
        if h.free_symbols - {U} - f.free_symbols:
            continue
        return u, du, sp.simplify(h)
    return None


def tecnicas_integracion(f, var):
    """Lista de técnicas usadas para integrar ``f`` (en español, sin duplicados)."""
    if integral_trigonometrica(f, var) is not None:
        return ["Identidades trigonométricas", "Fórmulas inmediatas"]
    if sustitucion_simple(f, var) is not None:
        return ["Sustitución (cambio de variable u)"]
    tecnicas = []
    racional = f.is_rational_function(var) and not f.is_polynomial(var)
    if racional:
        try:
            descompuesta = sp.apart(f, var)
            if descompuesta != f:
                tecnicas.append("Fracciones parciales")
            F = sp.integrate(descompuesta, var)
            if F.has(sp.log):
                tecnicas.append("Fórmula ∫du/u = ln|u|")
            if F.has(sp.atan):
                tecnicas.append("Fórmula de arcotangente")
        except Exception:
            pass
        return tecnicas or ["Integración directa"]
    reglas = []
    if sp.count_ops(f) <= _LIMITE_OPS_PASOS:
        try:
            _recorrer_reglas(integral_steps(f, var), reglas)
        except Exception:
            reglas = []
    for r in reglas:
        nombre = _NOMBRES_TECNICAS.get(r)
        # «No sé» de manualintegrate no significa que no haya primitiva: SymPy la halló por otro camino
        if nombre and nombre not in tecnicas and r != "DontKnowRule":
            tecnicas.append(nombre)
    # Si se usaron técnicas "fuertes", la regla de la potencia es solo auxiliar.
    if len(tecnicas) > 1 and "Regla de la potencia" in tecnicas:
        tecnicas.remove("Regla de la potencia")
    return tecnicas or ["Integración directa"]


# ---------------------------------------------------------------------------
# Verificación
# ---------------------------------------------------------------------------

SIMBOLICA = "simbólica"
NUMERICA = "numérica"


def _es_cero_numericamente(expr, var, intentos=12, tolerancia=1e-9):
    """Evalúa ``expr`` en puntos aleatorios; True si es ≈0 en todos los válidos."""
    rng = random.Random(12345)
    validos = 0
    for _ in range(intentos * 3):
        punto = rng.choice([-1, 1]) * rng.uniform(0.2, 3.0)
        try:
            valor = complex(expr.subs(var, punto).evalf(30))
        except (TypeError, ValueError, ZeroDivisionError):
            continue
        if valor != valor or abs(valor) == float("inf"):  # NaN o infinito
            continue
        if abs(valor) > tolerancia:
            return False
        validos += 1
        if validos >= intentos:
            break
    return validos >= 3


def _a_real(exprs, var):
    """Sustituye ``var`` por un símbolo real (necesario para derivar |u|)."""
    real = sp.Symbol(str(var), real=True)
    return [e.subs(var, real) for e in exprs], real


def verificar_antiderivada(F, f, var):
    """Comprueba que F'(x) = f(x). Devuelve SIMBOLICA, NUMERICA o None."""
    (F, f), var = _a_real([F, f], var)
    diferencia = sp.diff(F, var) - f
    try:
        if sp.simplify(diferencia) == 0:
            return SIMBOLICA
    except Exception:
        pass
    if _es_cero_numericamente(diferencia, var):
        return NUMERICA
    return None


# ---------------------------------------------------------------------------
# Integral indefinida
# ---------------------------------------------------------------------------


def _mas_simple(*formas):
    # Se mide lo que verá el alumno: la longitud del LaTeX
    return min(formas, key=lambda e: (len(sp.latex(e)), sp.count_ops(e)))


def _constante_simple(c):
    r = sp.radsimp(c)
    formas = [c, r, sp.factor(r), sp.sqrtdenest(r)]
    if c.is_number and c.has(sp.Pow) and c.is_extended_real and c != 0:
        # √2·⁴√5·√(√5−1)/5 = √(10 − 2√5)/5: se juntan los radicales en uno solo
        cuadrado = sp.radsimp(sp.expand(c**2))
        raiz = sp.sqrt(cuadrado)
        raiz = _mas_simple(raiz, sp.radsimp(raiz), sp.sqrt(sp.factor(cuadrado)))
        formas.append(raiz if c.is_positive else -raiz)
    return _mas_simple(*formas)


def _polinomio_simple(a, var):
    """x**2 + x*(-1/2 + sqrt(5)/2) + 1 con cada coeficiente en su forma más corta."""
    a = sp.expand(a)
    if not a.is_polynomial(var):
        return a
    return sp.Add(*[_constante_simple(c) * var**k for (k,), c in sp.Poly(a, var).terms()])


def presentar_primitiva(F, var):
    """Forma de libro: junta los logaritmos con el mismo argumento y simplifica
    radicales en coeficientes y en arcotangentes. Si algo sale peor, se deja F."""
    if not F.has(sp.log, sp.atan):
        return F
    logs, otros = {}, []
    for t in sp.Add.make_args(F):
        c, nucleo = t.as_independent(var, as_Add=False)
        if isinstance(nucleo, sp.log):
            arg = nucleo.args[0]
            logs[arg] = logs.get(arg, 0) + c
        elif isinstance(nucleo, sp.atan):
            arg = sp.radsimp(nucleo.args[0])
            arg = _mas_simple(nucleo.args[0], arg, sp.factor(arg),
                              _polinomio_simple(sp.radsimp(sp.expand(arg)), var))
            otros.append(_constante_simple(c) * sp.atan(arg))
        else:
            otros.append(t)
    G = sp.Add(*[_constante_simple(c) * sp.log(_polinomio_simple(a, var))
                 for a, c in logs.items()], *otros)
    return G if len(sp.latex(G)) <= len(sp.latex(F)) else F


def _es_no_negativo(arg, var, real):
    if arg.subs(var, real).is_nonnegative:
        return True
    # Cuadrática a·x² + b·x + c con a > 0 y discriminante < 0: siempre positiva
    if arg.is_polynomial(var):
        p = sp.Poly(arg, var)
        if p.degree() == 2:
            a, b, c = p.all_coeffs()
            return bool(a.is_positive and (b**2 - 4 * a * c).is_negative)
    return False


def logs_con_valor_absoluto(F, f, var):
    """Escribe ln|u| en lugar de ln(u), como en los libros de cálculo real.

    Solo se cambia un logaritmo si su argumento puede ser negativo y si ese
    logaritmo NO aparece ya en el integrando (∫ln x dx = x ln x − x se deja
    igual, porque ln x solo existe para x > 0).
    """
    real = sp.Symbol(str(var), real=True)
    en_integrando = {a.args[0] for a in f.atoms(sp.log)}

    def cambiar(arg):
        if arg in en_integrando or isinstance(arg, sp.Abs):
            return sp.log(arg)
        if _es_no_negativo(arg, var, real):
            return sp.log(arg)
        return sp.log(sp.Abs(arg))

    return F.replace(lambda e: isinstance(e, sp.log) and len(e.args) == 1,
                     lambda e: cambiar(e.args[0]))


def integral_indefinida(f, var):
    """Integra ``f`` respecto a ``var`` y verifica el resultado derivando.

    Devuelve un dict con: ``primitiva`` (SymPy), ``primitiva_mostrar`` (con
    ln|u|), ``tecnicas``, ``verificacion`` (SIMBOLICA, NUMERICA o None) y
    ``elemental`` (False si SymPy no encontró primitiva).
    """
    F = sp.integrate(f, var)
    elemental = not F.has(sp.Integral)
    verificacion = None
    if elemental:
        # Se elige la forma más compacta entre varias equivalentes. La que
        # sale de la sustitución suele ser la de los libros: 1/(18(1−8x³)³).
        candidatos = [F, sp.simplify(F)]
        sust = sustitucion_simple(f, var)
        if sust is not None:
            u, _, h = sust
            G = sp.integrate(h, U)
            if not G.has(sp.Integral):
                candidatos.insert(0, G.subs(U, u))
        verificados = []
        for c in candidatos:
            v = verificar_antiderivada(c, f, var)
            if v:
                verificados.append((sp.count_ops(c), len(verificados), c, v))
        if verificados:
            _, _, F, verificacion = min(verificados)
            G = presentar_primitiva(F, var)
            if G is not F:
                v = verificar_antiderivada(G, f, var)
                if v:
                    F, verificacion = G, v
    # Integrales trigonométricas: forma de libro (sec, csc, cot), si se verifica
    trig = integral_trigonometrica(f, var)
    if trig is not None:
        v = verificar_antiderivada(trig["primitiva"], f, var)
        if v:
            F, verificacion, elemental = trig["primitiva"], v, True
    return {
        "primitiva": F,
        "primitiva_mostrar": logs_con_valor_absoluto(F, f, var) if elemental else F,
        "tecnicas": tecnicas_integracion(f, var),
        "verificacion": verificacion,
        "elemental": elemental,
    }


# ---------------------------------------------------------------------------
# Integral definida (detecta integrales impropias)
# ---------------------------------------------------------------------------


def _es_finito(valor):
    return valor.is_finite is True or (
        valor.is_number and not valor.has(sp.oo, -sp.oo, sp.zoo, sp.nan)
    )


def puntos_singulares(f, var, a, b):
    """Puntos de [a, b] donde ``f`` no es continua (None si no se puede saber)."""
    intervalo = sp.Interval(a, b)
    try:
        dominio = continuous_domain(f, var, intervalo)
    except Exception:
        return _ceros_del_denominador(f, var, intervalo)
    faltantes = sp.Complement(intervalo, dominio)
    if faltantes == sp.EmptySet:
        return []
    if isinstance(faltantes, sp.FiniteSet):
        return sorted(faltantes, key=lambda p: float(p))
    return None  # Intervalos completos fuera del dominio (p. ej. sqrt(x) en [-1, 1])


def _ceros_del_denominador(f, var, intervalo):
    """Respaldo cuando SymPy no puede calcular el dominio continuo."""
    try:
        ceros = sp.solveset(sp.denom(sp.together(f)), var, intervalo)
    except Exception:
        return None
    if isinstance(ceros, sp.FiniteSet):
        return sorted(ceros, key=lambda p: float(p))
    return None


def integral_definida(f, var, a, b):
    """Calcula ∫ₐᵇ f con valor exacto y avisa si es impropia o diverge.

    Devuelve un dict con: ``valor`` (exacto o None), ``decimal`` (float o
    None), ``impropia`` (bool), ``converge`` (bool o None si no se sabe),
    ``singulares`` (lista), ``mensaje`` (str) y ``primitiva``.
    """
    if a == b:
        return {"valor": sp.Integer(0), "decimal": 0.0, "impropia": False,
                "converge": True, "singulares": [], "mensaje": "", "primitiva": None}

    # En cálculo real la variable es real (simplifica |x|, raíces reales, etc.).
    real = sp.Symbol(str(var), real=True)
    f, var = f.subs(var, real), real

    signo = 1
    if (b - a).is_negative:
        a, b, signo = b, a, -1

    singulares = puntos_singulares(f, var, a, b)
    if singulares is None:
        return {"valor": None, "decimal": None, "impropia": True, "converge": None,
                "singulares": [], "primitiva": None,
                "mensaje": "La función no está definida (en los reales) en parte del intervalo."}

    impropia = bool(singulares) or a.is_infinite or b.is_infinite
    cortes = [a] + [p for p in singulares if a < p < b] + [b]

    total = sp.Integer(0)
    for izq, der in zip(cortes[:-1], cortes[1:]):
        parte = sp.integrate(f, (var, izq, der))
        if parte.has(sp.Integral):
            # Sin primitiva elemental: aproximación numérica.
            parte = sp.Integral(f, (var, izq, der)).evalf(20)
        if parte.has(sp.nan) or not _es_finito(parte):
            return {"valor": None, "decimal": None, "impropia": True, "converge": False,
                    "singulares": singulares, "primitiva": None,
                    "mensaje": f"La integral es impropia y DIVERGE: en el tramo [{izq}, {der}] "
                               f"el área no es finita."}
        total += parte

    total = sp.simplify(signo * total)
    if total.has(sp.I) or total.is_extended_real is False:
        return {"valor": total, "decimal": None, "impropia": impropia, "converge": None,
                "singulares": singulares, "primitiva": None,
                "mensaje": "El resultado es complejo: la función no es real en todo el "
                           "intervalo (p. ej. x**(1/3) con x < 0; usa cbrt(x) para la raíz real)."}
    mensaje = ""
    if impropia:
        puntos = ", ".join(str(p) for p in singulares) or "límite infinito"
        mensaje = f"Integral impropia (problema en: {puntos}); converge."
    return {"valor": total, "decimal": float(total.evalf()), "impropia": impropia,
            "converge": True, "singulares": singulares, "mensaje": mensaje,
            "primitiva": sp.integrate(f, var)}


# ---------------------------------------------------------------------------
# Comparar dos primitivas
# ---------------------------------------------------------------------------


def comparar_primitivas(F1, F2, var):
    """Dos primitivas son correctas a la vez si difieren en una constante.

    Devuelve dict: ``equivalentes`` (bool), ``constante`` (F1 − F2 si es
    constante), ``verificacion`` (SIMBOLICA, NUMERICA o None).
    """
    (F1, F2), var = _a_real([F1, F2], var)
    derivada_diferencia = sp.diff(F1 - F2, var)
    verificacion = None
    try:
        if sp.simplify(derivada_diferencia) == 0:
            verificacion = SIMBOLICA
    except Exception:
        pass
    if verificacion is None and _es_cero_numericamente(derivada_diferencia, var):
        verificacion = NUMERICA
    constante = None
    if verificacion:
        constante = sp.simplify(F1 - F2)
        if constante.has(var) or not constante.is_number:  # p. ej. ln|x| vs ln(x)+C por tramos
            constante = None
    return {"equivalentes": verificacion is not None, "constante": constante,
            "verificacion": verificacion}
