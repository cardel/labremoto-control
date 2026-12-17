"""Lazo de velocidad con el PI de la p. 82 (Kp = 0.03, Ki = 0.25, Kd = 0, escalón de 1 V).

La tesis no tabula sobrepaso ni tiempo de establecimiento: solo muestra las
figuras 71 (servo real), 72 (emulación en RTAI) y 73 (simulación en XMLLAB),
p. 82 y 83. Las cifras de comparación son lecturas a ojo de esas figuras, de
ahí las tolerancias de 0.05 en amplitud y de 0.2 a 0.3 s en tiempo.
"""

import numpy as np
import pytest

from labremoto import datos_tesis as d
from labremoto.simulacion import metricas_escalon


def maximos_locales(c, desde=0.0):
    y = c.y
    k = np.nonzero((y[1:-1] > y[:-2]) & (y[1:-1] >= y[2:]))[0] + 1
    k = k[c.t[k] >= desde]
    return c.t[k], y[k]


def test_error_final_nulo(pi_tesis_lineal, pi_tesis_no_lineal):
    """El PI lleva el error a cero, como en las tres figuras."""
    for c in (pi_tesis_lineal, pi_tesis_no_lineal):
        assert abs(metricas_escalon(c.t, c.y, 1.0).error_final) < 0.01


def test_lineal_primer_maximo_como_figura72(pi_tesis_lineal):
    t, y = maximos_locales(pi_tesis_lineal)
    assert y[0] == pytest.approx(d.FIG72_PRIMER_MAXIMO, abs=0.05)
    assert t[0] == pytest.approx(d.FIG72_TIEMPO_PRIMER_MAXIMO_S, abs=0.2)


def test_lineal_periodo_de_oscilacion_como_figura72(pi_tesis_lineal):
    t, _ = maximos_locales(pi_tesis_lineal, desde=1.5)
    assert np.mean(np.diff(t[:4])) == pytest.approx(d.FIG72_PERIODO_S, abs=0.1)


@pytest.mark.xfail(
    strict=True,
    reason="en la figura 72 la oscilación de 1 Hz casi no decae (1.06 hacia 4.9 s); el modelo "
    "lineal discreto la amortigua con constante de 2 s (polos -0.48 +- 6.07j)",
)
def test_lineal_amplitud_tardia_como_figura72(pi_tesis_lineal):
    _t, y = maximos_locales(pi_tesis_lineal, desde=4.5)
    assert y[0] == pytest.approx(d.FIG72_MAXIMO_FINAL, abs=0.02)


def test_no_lineal_tiempo_de_pico_como_figura73(pi_tesis_no_lineal):
    met = metricas_escalon(pi_tesis_no_lineal.t, pi_tesis_no_lineal.y, 1.0)
    assert met.tiempo_pico == pytest.approx(d.FIG73_TIEMPO_PICO_S, abs=0.3)


def test_lineal_pico_y_establecimiento_como_figura73(pi_tesis_lineal):
    met = metricas_escalon(pi_tesis_lineal.t, pi_tesis_lineal.y, 1.0)
    assert met.pico == pytest.approx(d.FIG73_PICO, abs=0.03)
    assert met.establecimiento == pytest.approx(d.FIG73_ESTABLECIMIENTO_S, abs=1.0)


@pytest.mark.xfail(
    strict=True,
    reason="con la zona muerta de 0.1 V el PI arranca tarde y la integral acumulada da 15 % de "
    "sobrepaso; la figura 73 muestra cerca de 6 %, y la figura 71 (servo real) cerca de 40 %",
)
def test_no_lineal_pico_como_figura73(pi_tesis_no_lineal):
    met = metricas_escalon(pi_tesis_no_lineal.t, pi_tesis_no_lineal.y, 1.0)
    assert met.pico == pytest.approx(d.FIG73_PICO, abs=0.03)


@pytest.mark.xfail(
    strict=True,
    reason="el servo real (figura 71) sube hasta 1.4; ningún modelo reproduce ese pico, que "
    "incluye el ruido y los saltos de 0.2 V del contador",
)
def test_no_lineal_pico_como_figura71(pi_tesis_no_lineal):
    met = metricas_escalon(pi_tesis_no_lineal.t, pi_tesis_no_lineal.y, 1.0)
    assert met.pico == pytest.approx(d.FIG71_PICO, abs=0.1)


def test_metricas_casos_limite():
    t = np.linspace(0, 1, 11)
    assert metricas_escalon(t, np.ones(11), 1.0).establecimiento == 0.0
    assert metricas_escalon(t, np.zeros(11), 1.0).establecimiento == float("inf")
