"""Hallazgos críticos #1 a #4: pasos, sustitución, impropias y comparación."""
import sympy as sp

from nucleo.calculo import (
    NUMERICA, SIMBOLICA, comparar_primitivas, integral_definida,
    integral_indefinida, pasos_derivada_polinomio, pasos_integral_polinomio,
    terminos_polinomio,
)

x = sp.Symbol("x")


# --- #1 Pasos término por término -----------------------------------------

def test_terminos_en_orden_coeficiente_exponente():
    assert terminos_polinomio(3 * x**2 + 5, x) == [(3, 2), (5, 0)]


def test_pasos_derivada_correctos():
    # Antes mostraba "d/dx(2x^3) = 6x^2" para 3x²+5.
    assert pasos_derivada_polinomio(3 * x**2 + 5, x) == [
        "d/dx(3*x**2) = 6*x",
        "d/dx(5) = 0",
    ]


def test_pasos_integral_correctos():
    assert pasos_integral_polinomio(3 * x**2 - 2 * x + 5, x) == [
        "∫ 3*x**2 dx = x**3",
        "∫ -2*x dx = -x**2",
        "∫ 5 dx = 5*x",
    ]


def test_pasos_no_polinomio():
    assert pasos_derivada_polinomio(sp.sin(x), x) is None


# --- #2 Integración (incluida la sustitución que antes fallaba) -----------

def test_sustitucion_caso_que_fallaba():
    f = 4 * x**2 / (1 - 8 * x**3) ** 4
    r = integral_indefinida(f, x)
    assert r["verificacion"] == SIMBOLICA
    # Resultado de libro: 1/(18(1-8x³)³) + C
    assert sp.simplify(sp.diff(r["primitiva"] - 1 / (18 * (1 - 8 * x**3) ** 3), x)) == 0
    assert r["primitiva_mostrar"] == 1 / (18 * (1 - 8 * x**3) ** 3)  # forma de libro
    assert r["tecnicas"] == ["Sustitución (cambio de variable u)"]


def test_tecnicas_detectadas():
    assert "Integración por partes" in integral_indefinida(x * sp.exp(x), x)["tecnicas"]
    assert "Fracciones parciales" in integral_indefinida(
        (2 * x + 5) / ((x - 1) * (x + 2)), x)["tecnicas"]


def test_ln_valor_absoluto():
    r = integral_indefinida(1 / x, x)
    assert r["primitiva_mostrar"] == sp.log(sp.Abs(x))
    assert r["verificacion"] in (SIMBOLICA, NUMERICA)


def test_ln_x_en_integrando_no_lleva_abs():
    r = integral_indefinida(sp.log(x), x)
    assert not r["primitiva_mostrar"].has(sp.Abs)


def test_ln_de_argumento_positivo_no_lleva_abs():
    r = integral_indefinida(2 * x / (x**2 + 1), x)
    assert r["primitiva_mostrar"] == sp.log(x**2 + 1)


def test_sin_primitiva_elemental():
    r = integral_indefinida(sp.exp(-x**2) * sp.log(x), x)
    assert r["verificacion"] is None or r["elemental"]


# --- #3 Integral definida e impropias --------------------------------------

def test_definida_exacta():
    r = integral_definida(sp.sin(x), x, sp.Integer(0), sp.pi)
    assert r["valor"] == 2 and not r["impropia"]


def test_diverge_por_singularidad_interior():
    r = integral_definida(1 / x, x, sp.Integer(-1), sp.Integer(1))
    assert r["converge"] is False and r["impropia"]
    r = integral_definida(1 / x**2, x, sp.Integer(-1), sp.Integer(1))
    assert r["converge"] is False


def test_impropia_convergente():
    r = integral_definida(1 / sp.sqrt(x), x, sp.Integer(0), sp.Integer(1))
    assert r["valor"] == 2 and r["impropia"] and r["converge"]
    r = integral_definida(1 / x**2, x, sp.Integer(1), sp.oo)
    assert r["valor"] == 1 and r["impropia"]
    r = integral_definida(1 / sp.real_root(x, 3), x, sp.Integer(-1), sp.Integer(1))
    assert r["converge"] is True and r["valor"] == 0


def test_limites_invertidos():
    assert integral_definida(x, x, sp.Integer(2), sp.Integer(0))["valor"] == -2


def test_fuera_del_dominio_real():
    assert integral_definida(sp.sqrt(x), x, sp.Integer(-1), sp.Integer(1))["valor"] is None


# --- #4 Comparar primitivas ------------------------------------------------

def test_primitivas_que_difieren_en_constante():
    r = comparar_primitivas(sp.sin(x)**2, -sp.cos(x)**2, x)
    assert r["equivalentes"] and r["constante"] == 1


def test_ln_abs_vs_ln():
    assert comparar_primitivas(sp.log(sp.Abs(x)), sp.log(x), x)["equivalentes"]


def test_formas_distintas_libro():
    # Respuesta de la calculadora vs. forma de libro del caso de sustitución
    calc = -1 / (9216 * x**9 - 3456 * x**6 + 432 * x**3 - 18)
    libro = 1 / (18 * (1 - 8 * x**3) ** 3)
    assert comparar_primitivas(calc, libro, x)["equivalentes"]


def test_primitivas_distintas():
    assert not comparar_primitivas(x**2, x**3, x)["equivalentes"]


def test_presentacion_de_libro_fracciones_parciales():
    """∫1/(x³+1): ln sin |·| en la cuadrática positiva y arcotangente simplificada."""
    from nucleo.calculo import integral_indefinida
    r = integral_indefinida(1 / (x**3 + 1), x)
    assert r["verificacion"]
    texto = sp.latex(r["primitiva_mostrar"])
    assert r"\left|{x + 1}\right|" in texto
    assert r"\log{\left(x^{2} - x + 1 \right)}" in texto
    assert r"\left(2 x - 1\right)" in texto


def test_presentacion_junta_logaritmos_repetidos():
    from nucleo.calculo import integral_indefinida
    r = integral_indefinida(1 / (x**5 + 1), x)
    assert r["verificacion"]
    F = r["primitiva_mostrar"]
    argumentos = [l.args[0] for l in F.atoms(sp.log)]
    assert len(argumentos) == len(set(argumentos)) == 3
