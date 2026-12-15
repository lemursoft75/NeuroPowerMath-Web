"""Operaciones que usa la interfaz web: resultados de referencia y formato JSON."""
import json

import pytest

import api
from nucleo.parser import ErrorEntrada


def ejecutar(op, **datos):
    texto = api.ejecutar(op, json.dumps(datos))
    json.loads(texto)  # siempre JSON válido (sin NaN/Infinity)
    r = json.loads(texto)
    return r


def ok(op, **datos):
    r = ejecutar(op, **datos)
    assert r["ok"], r.get("error")
    return r


def avisos(r, nivel=None):
    return [b for b in r["bloques"] if b["tipo"] == "aviso" and (nivel is None or b["nivel"] == nivel)]


def test_json_valido_aunque_haya_asintotas():
    r = ok("graficar", expr="tan(x); 1/x", xmin="-5", xmax="5")
    assert any(v is None for v in r["grafica"]["trazas"][0]["y"])


def test_entrada_maliciosa_rechazada():
    r = ejecutar("derivar", expr="__import__('os').system('ls')")
    assert not r["ok"] and "no reconocido" in r["error"]


def test_operacion_desconocida():
    assert not ejecutar("borrar_todo")["ok"]


@pytest.mark.parametrize("modo, expr", [("", "3x^2 + sen(x)"), ("edo", "y'' + 4y = 0"),
                                        ("sistema", "2x + 3y = 12; x - y = 2"), ("", "|x - 1|")])
def test_vista_previa(modo, expr):
    assert ok("vista_previa", expr=expr, modo=modo)["latex"]


def test_derivada_y_parcial():
    assert ok("derivar", expr="3x^2 + 5")["resultado_latex"] == "6 x"
    assert ok("derivar", expr="x^2 y + y^3", variable="y")["resultado_latex"] == "x^{2} + 3 y^{2}"
    r = ejecutar("derivar", expr="x^2 y")
    assert not r["ok"] and "Variable" in r["error"]
    assert ok("derivar", expr="sin(x)", orden="2")["resultado_latex"] == r"- \operatorname{sen}{\left(x \right)}"


def test_integral_verificada():
    r = ok("integrar", expr="x exp(x^2)")
    assert r["resultado_latex"] == r"\frac{e^{x^{2}}}{2} + C"
    assert avisos(r, "ok")
    # El paso de sustitución usa u = x², no u = e^(x²)
    pasos = [i["latex"] for b in r["bloques"] if b["tipo"] == "pasos" for i in b["items"]]
    assert any("u = x^{2}" in p for p in pasos)


def test_integral_por_partes_muestra_u_dv():
    r = ok("integrar", expr="x exp(x)")
    pasos = [i["latex"] for b in r["bloques"] if b["tipo"] == "pasos" for i in b["items"]]
    assert any("u = x" in p and "dv = e^{x}" in p for p in pasos)


def test_integral_sin_primitiva_elemental_lo_dice():
    r = ok("integrar", expr="exp(-x^2)")
    assert any("erf" in a["texto"] for a in avisos(r, "info"))


def test_definida_e_impropias():
    assert ok("definida", expr="sin(x)", a="0", b="pi")["resultado_latex"] == "2"
    assert ok("definida", expr="exp(-x^2)", a="-oo", b="oo")["resultado_latex"] == r"\sqrt{\pi}"
    r = ok("definida", expr="1/x", a="-1", b="1")
    assert avisos(r, "error") and r["resultado_latex"] == ""


def test_doble_region_no_rectangular():
    assert ok("doble", expr="x*y", x_a="0", x_b="1", y_a="0", y_b="x")["resultado_latex"] == r"\frac{1}{8}"
    assert ok("doble", expr="x+y", x_a="0", x_b="y", y_a="0", y_b="2", orden="dxdy")["resultado_latex"] == "4"


def test_solido_discos_y_arandelas():
    assert ok("solido", expr="sqrt(x)", a="0", b="4")["resultado_latex"] == r"8 \pi"
    assert ok("solido", expr="x", interior="x^2", a="0", b="1")["resultado_latex"] == r"\frac{2 \pi}{15}"


def test_limites():
    assert ok("limite", expr="sin(x)/x", punto="0")["resultado_latex"] == "1"
    assert ok("limite", expr="(1+1/x)^x", punto="oo")["resultado_latex"] == "e"
    assert ok("limite", expr="1/x", punto="0")["resultado_latex"] == r"\text{no existe}"
    assert ok("limite", expr="1/x", punto="0", lado="derecha")["resultado_latex"] == r"\infty"


def test_taylor():
    r = ok("taylor", expr="exp(x)", punto="0", orden="3")
    assert r["resultado_latex"] == r"\frac{x^{3}}{6} + \frac{x^{2}}{2} + x + 1"


def test_ecuaciones():
    assert ok("ecuacion", expr="x^2 - 5x + 6 = 0")["resultado_latex"] == "x = 2, x = 3"
    r = ok("ecuacion", expr="x^3 - 3x + 1 = 0")  # caso irreducible
    assert "i" not in r["resultado_latex"].replace("pi", "").replace("\\left", "").replace("\\right", "")
    assert "cos" in r["resultado_latex"]
    r = ok("ecuacion", expr="cos(x) = x")       # sin forma cerrada: numérica
    assert "0.739085133" in r["resultado_latex"]
    r = ok("ecuacion", expr="x^2 + 1 = 0")
    assert any(b["tipo"] == "pasos" and "complejas" in b["titulo"] for b in r["bloques"])


def test_sistemas():
    assert ok("sistema", expr="2x+3y=12; x-y=2")["resultado_latex"] == r"x = \frac{18}{5},\; y = \frac{8}{5}"
    assert avisos(ok("sistema", expr="x+y=1; 2x+2y=2"), "info")
    assert avisos(ok("sistema", expr="x+y=1; x+y=2"), "error")
    assert ok("sistema", expr="x^2+y^2=25; x-y=1")["ok"]


def test_edo_con_condiciones_iniciales():
    r = ok("edo", expr="y'' + 4y = 0", condiciones="y(0)=1, y'(0)=0")
    assert r["resultado_latex"] == r"y{\left(x \right)} = \cos{\left(2 x \right)}"
    assert "grafica" in r
    r = ok("edo", expr="y'' - 5y' + 6y = exp(x)")
    assert r["resultado_latex"] == r"y{\left(x \right)} = C_{1} e^{2 x} + C_{2} e^{3 x} + \frac{e^{x}}{2}"
    assert not ejecutar("edo", expr="y'' = 0", condiciones="y0 = 1")["ok"]


def test_comparar_primitivas():
    assert avisos(ok("comparar", f1="sin(x)^2", f2="-cos(x)^2"), "ok")
    assert avisos(ok("comparar", f1="ln|x|", f2="ln(x)"), "ok")
    assert avisos(ok("comparar", f1="x^2", f2="x^3"), "error")


def test_evaluar():
    r = ok("evaluar", expr="sqrt(2)*sqrt(8) + pi", digitos="20")
    assert r["resultado_latex"] == r"\pi + 4"


def test_modulos_registrados():
    modulos = ok("modulos")["modulos"]
    assert {m["categoria"] for m in modulos} == {"Eléctrica", "Mecánica", "Civil", "Economía y finanzas"}
    for m in modulos:  # cada módulo funciona con sus valores de ejemplo
        valores = {c["id"]: c["valor"] or c["ejemplo"] for c in m["campos"]}
        r = ejecutar("modulo", id=m["id"], valores=valores)
        assert r["ok"], (m["id"], r.get("error"))


@pytest.mark.parametrize("expr, exacto, decimal", [
    ("2 + 3 × 4", "14", None),
    ("(15 − 3) ÷ 4", "3", None),
    ("1/3 + 1/6", r"\frac{1}{2}", "0.5"),
    ("0.1 + 0.2", r"\frac{3}{10}", "0.3"),  # exacto, sin el error del punto flotante
    ("√2 × √8", "4", None),
    ("15% × 200", "30", None),
    ("sen(30°)", r"\frac{1}{2}", "0.5"),
    ("5!", "120", None),
    ("2^10", "1024", None),
    ("∛27", "3", None),
    ("√8", r"2 \sqrt{2}", "2.82842712474619"),
])
def test_calculadora_numerica(expr, exacto, decimal):
    r = api.op_aritmetica({"expr": expr})
    assert r["resultado_latex"] == exacto
    latex = [b["latex"] for b in r["bloques"] if b["tipo"] == "ecuacion"]
    if decimal is None:
        assert len(latex) == 1
    else:
        assert latex[1] == rf"\approx {decimal}"


@pytest.mark.parametrize("expr, mensaje", [
    ("1/0", "división entre cero"),
    ("x + 1", "trabaja con números"),
    ("2x = 6", "trabaja con números"),
    ("2 = 2", "no resuelve ecuaciones"),
    ("3 +", "termina"),
])
def test_calculadora_numerica_errores(expr, mensaje):
    with pytest.raises(ErrorEntrada, match=mensaje):
        api.op_aritmetica({"expr": expr})


def test_vista_previa_de_varias_funciones_para_graficar():
    # Los ejemplos de «Graficar funciones» usan ; y no deben marcar error en la vista previa
    for expr in ["sen(x); cos(x)", "x^3 - 3x; 3x^2 - 3", "e^x; ln(x)"]:
        assert ";" in api.op_vista_previa({"expr": expr, "modo": "lista"})["latex"]
