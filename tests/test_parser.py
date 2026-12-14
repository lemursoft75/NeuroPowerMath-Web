"""Hallazgo crítico #7: la entrada del usuario no debe poder ejecutar código."""
import pytest
import sympy as sp

from nucleo.parser import ErrorEntrada, parsear, parsear_numero

x, y = sp.symbols("x y")


@pytest.mark.parametrize("ataque", [
    "__import__('os').system('echo HACK')",
    "().__class__.__bases__[0].__subclasses__()",
    "exec('1')",
    "eval('1')",
    "open('/etc/passwd').read()",
    "lambda: 1",
    "x.__class__",
    "[x for x in (1,)]",
    "sympify('1')",
    "lambdify(x, x)",
    "x; import os",
    "'texto'",
    "x if 1 else 2",
])
def test_rechaza_codigo_python(ataque, capfd):
    with pytest.raises(ErrorEntrada):
        parsear(ataque)
    assert "HACK" not in capfd.readouterr().out


@pytest.mark.parametrize("texto, esperado", [
    ("3*x**2 + 5", 3 * x**2 + 5),
    ("3x^2 + 5", 3 * x**2 + 5),           # notación de cuaderno
    ("2x(x+1)", 2 * x * (x + 1)),
    ("sen(x) + cos(x)", sp.sin(x) + sp.cos(x)),
    ("ln(x)", sp.log(x)),
    ("e^x", sp.exp(x)),
    ("√(x)", sp.sqrt(x)),
    ("π*x²", sp.pi * x**2),
    ("log10(100)", sp.Integer(2)),
    ("x*y", x * y),
    ("1.5e3", sp.Float(1500)),
    ("cbrt(-8)", sp.Integer(-2)),          # raíz cúbica real
    ("√2·√8", sp.Integer(4)),
    ("2πx", 2 * sp.pi * x),
    ("e^(i π)", sp.Integer(-1)),
    ("|x - 1|", sp.Abs(x - 1)),
])
def test_notacion_aceptada(texto, esperado):
    assert sp.simplify(parsear(texto) - esperado) == 0


def test_ecuacion_con_igual():
    assert parsear("x^2 - 4 = 0") == sp.Eq(x**2 - 4, 0)
    assert parsear("Eq(3x - 9, 0)") == sp.Eq(3 * x - 9, 0)


def test_mensaje_claro_para_nombre_desconocido():
    with pytest.raises(ErrorEntrada, match="xy"):
        parsear("xy + 1")


def test_limites_exactos():
    assert parsear_numero("pi") == sp.pi
    assert parsear_numero("sqrt(2)/2") == sp.sqrt(2) / 2
    assert parsear_numero("oo") == sp.oo
    with pytest.raises(ErrorEntrada):
        parsear_numero("x + 1")


# --- Mensajes de error claros (sin jerga de Python) ---------------------------

@pytest.mark.parametrize("texto, pista", [
    ("1/^(5)+1", "Falta la base de la potencia"),
    ("^2", "Falta la base de la potencia"),
    ("1/(^5)", "Falta la base de la potencia"),
    ("x^2+", "termina en '+'"),
    ("(x+1", "Falta cerrar un paréntesis"),
    ("x+1)", "Sobra un paréntesis"),
    ("sin()", "paréntesis vacíos"),
    ("2*/x", "dos operadores seguidos"),
    ("/x", "no puede empezar con '/'"),
    ("3..2", "Número mal escrito"),
    ("1.2.3", "Número mal escrito"),
])
def test_errores_explicados(texto, pista):
    with pytest.raises(ErrorEntrada) as e:
        parsear(texto)
    mensaje = str(e.value)
    assert pista in mensaje
    assert "syntax" not in mensaje and "<string>" not in mensaje


@pytest.mark.parametrize("texto", ["x**2", "x*-2", "2^-x", "1/x^5+1", "1.5x", ".5+1", "x^2.5"])
def test_expresiones_validas_no_se_confunden_con_errores(texto):
    parsear(texto)
