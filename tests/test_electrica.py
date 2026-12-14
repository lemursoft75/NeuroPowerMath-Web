"""Hallazgos críticos #5 (Y-Δ) y #6 (termomagnético)."""
import pytest

from nucleo.electrica import (
    ampacidad, calibre_minimo, delta_a_estrella, estrella_a_delta,
    interruptor_maximo,
)


def test_y_delta_ida_y_vuelta():
    # Antes (1,2,3) -> Δ -> Y regresaba (3,1,2).
    ra, rb, rc = delta_a_estrella(*estrella_a_delta(1, 2, 3))
    assert (ra, rb, rc) == pytest.approx((1, 2, 3))


def test_y_delta_valores_conocidos():
    # Estrella equilibrada: RΔ = 3·RY
    assert estrella_a_delta(10, 10, 10) == pytest.approx((30, 30, 30))
    assert delta_a_estrella(30, 30, 30) == pytest.approx((10, 10, 10))
    # Ra=1, Rb=2, Rc=3: P=11 -> Rab=11/3, Rbc=11, Rca=11/2
    assert estrella_a_delta(1, 2, 3) == pytest.approx((11 / 3, 11, 5.5))


def test_resistencia_no_positiva():
    with pytest.raises(ValueError):
        estrella_a_delta(0, 1, 1)


@pytest.mark.parametrize("calibre, esperado", [
    ("14", 15), ("12", 20), ("10", 30),   # NOM 240-4(d); antes daba 20, 30, 40
    ("8", 40), ("6", 50),
])
def test_interruptor_maximo_60C(calibre, esperado):
    assert interruptor_maximo(calibre, 60) == esperado


def test_interruptor_75C():
    assert interruptor_maximo("12", 75) == 20   # sigue limitado por 240-4(d)
    assert interruptor_maximo("8", 75) == 50
    assert interruptor_maximo("6", 75) == 60


@pytest.mark.parametrize("amperes, calibre", [
    (15, "14"), (20, "12"), (30, "10"), (40, "8"), (50, "6"),
])
def test_calibre_minimo(amperes, calibre):
    assert calibre_minimo(amperes, 60) == calibre


def test_nunca_recomienda_interruptor_mayor_a_ampacidad():
    for calibre in ("14", "12", "10", "8", "6", "4", "2", "1/0", "4/0"):
        for t in (60, 75, 90):
            assert interruptor_maximo(calibre, t) <= ampacidad(calibre, t)


def test_calibre_invalido():
    with pytest.raises(ValueError):
        interruptor_maximo("13")
