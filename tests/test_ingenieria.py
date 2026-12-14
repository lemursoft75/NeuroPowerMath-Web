"""Módulos de ingeniería y finanzas contra valores calculados a mano."""
import math

import pytest

from nucleo import ingenieria as ing


def valores(salida):
    return {r["etiqueta"]: r["valor"] for r in salida["resultados"]}


def test_formato():
    assert ing.formato(1234567.891) == "1,234,568"  # no se redondean enteros
    assert ing.formato(0.000123456) == "0.000123456"
    assert ing.formato(2.5) == "2.5"
    assert ing.formato(1e-7) == "1.00000e-07"


def test_numero_rechaza_coma_decimal_ambigua():
    with pytest.raises(ValueError, match="punto decimal"):
        ing.numero("1,000", "monto")


def test_resistencias():
    assert valores(ing.resistencias("100, 200", "serie"))["Resistencia equivalente"] == "300"
    assert valores(ing.resistencias("100, 100", "paralelo"))["Resistencia equivalente"] == "50"
    with pytest.raises(ValueError):
        ing.resistencias("100, 0", "paralelo")


def test_ohm():
    v = valores(ing.ley_ohm(voltaje="12", resistencia="4"))
    assert v["Corriente"] == "3" and v["Potencia disipada"] == "36"
    with pytest.raises(ValueError):
        ing.ley_ohm(voltaje="12", corriente="1", resistencia="12")


def test_viga_simplemente_apoyada():
    # P = 10 en el centro de L = 4 -> 5 y 5
    v = valores(ing.reacciones_viga("4", "10@2", ""))
    assert v["Reacción en A (x = 0)"] == "5" and v["Reacción en B (x = L)"] == "5"
    # q = 2 en toda la viga de 6 -> 6 y 6
    v = valores(ing.reacciones_viga("6", "", "2@0-6"))
    assert v["Reacción en A (x = 0)"] == "6" and v["Reacción en B (x = L)"] == "6"
    with pytest.raises(ValueError, match="fuera"):
        ing.reacciones_viga("4", "10@5", "")


def test_inercia():
    v = valores(ing.inercia_rectangular("20", "40"))
    assert v["Ix (eje centroidal horizontal)"] == "106,667"
    assert v["Módulo de sección Sx"] == "5,333.33"


def test_conversion_fuerza():
    v = valores(ing.conversion_fuerza("1", "kgf"))
    assert v["N"] == "9.80665"


def test_interes_compuesto():
    v = valores(ing.interes_compuesto("1000", "12", "1", "12"))
    assert v["Monto final"] == ing.formato(1000 * 1.01 ** 12)
    v = valores(ing.interes_compuesto("1000", "10", "1", "0"))
    assert v["Monto final"] == ing.formato(1000 * math.e ** 0.1)


def test_vpn_tir():
    # Inversión 100, recibe 110 en un año: TIR = 10 %, VPN(10 %) = 0
    v = valores(ing.vpn_tir("10", "-100, 110"))
    assert v["VPN"] == "0" and v["TIR"] == "10"
    v = valores(ing.vpn_tir("0", "-100, 50, 50, 50"))
    assert v["Periodo de recuperación"] == "2"


def test_amortizacion():
    # 10,000 a 12 % anual en 12 pagos: 888.49 (tabla financiera)
    v = valores(ing.amortizacion("10000", "12", "12"))
    assert v["Pago mensual"] == "888.488"


def test_punto_equilibrio():
    v = valores(ing.punto_equilibrio("50000", "120", "70"))
    assert v["Punto de equilibrio"] == "1,000"
    with pytest.raises(ValueError):
        ing.punto_equilibrio("100", "50", "60")


def test_pronostico():
    v = valores(ing.pronostico_demanda("100, 120, 140", "1"))
    assert v["Pronóstico periodo 4"] == "160" and v["R²"] == "1"
