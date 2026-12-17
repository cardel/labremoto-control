"""Lazo de velocidad con el PI de la p. 82 (Kp = 0.03, Ki = 0.25, Kd = 0, escalón de 1 V).

La tesis no tabula sobrepaso ni tiempo de establecimiento: solo muestra las
figuras 71 (servo real), 72 (emulación en RTAI) y 73 (simulación en XMLLAB),
p. 82 y 83. Las cifras de comparación son lecturas a ojo de esas figuras, de
ahí las tolerancias de 0.03 a 0.05 en amplitud, de 0.2 a 0.3 s en tiempo y de
0.5 s en el establecimiento. Ningún modelo reproduce la figura 73, que además
no concuerda con la 72.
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
    reason="en la figura 72 la oscilación de 1 Hz decae cerca de 0.8 por periodo (1.09 hacia "
    "2.9 s, 1.06 hacia 4.9 s); los polos del lazo lineal, -0.48 +- 6.07j, dan 0.61. La figura "
    "72 es el mismo modelo con el mismo PI, así que la diferencia está en la emulación en "
    "RTAI (realización del PI, integrador o paso), no en la planta; la zona muerta no la "
    "explica porque en régimen u = 0.21 V > 0.1 V. Causa no establecida",
)
def test_lineal_amplitud_tardia_como_figura72(pi_tesis_lineal):
    _t, y = maximos_locales(pi_tesis_lineal, desde=4.5)
    assert y[0] == pytest.approx(d.FIG72_MAXIMO_FINAL, abs=0.02)


def test_figuras_72_y_73_no_concuerdan():
    """La p. 83 dice que las dos figuras son el mismo modelo con el mismo PI.

    El primer máximo de la figura 72 (RTAI) y el de la figura 73 (XMLLAB) difieren en más
    que la suma de las dos tolerancias de lectura, 0.05 en amplitud y 0.2 s en tiempo en
    cada figura. El modelo lineal reproduce la 72.
    """
    assert abs(d.FIG73_PRIMER_MAXIMO - d.FIG72_PRIMER_MAXIMO) > 2 * 0.05
    assert d.FIG73_PRIMER_MAXIMO > 1 > d.FIG72_PRIMER_MAXIMO


def _como_figura73(c):
    t, y = maximos_locales(c)
    met = metricas_escalon(c.t, c.y, 1.0)
    assert y[0] == pytest.approx(d.FIG73_PRIMER_MAXIMO, abs=0.05)
    assert t[0] == pytest.approx(d.FIG73_TIEMPO_PRIMER_MAXIMO_S, abs=0.2)
    assert met.pico == pytest.approx(d.FIG73_PICO, abs=0.03)
    assert met.tiempo_pico == pytest.approx(d.FIG73_TIEMPO_PICO_S, abs=0.3)
    assert met.establecimiento == pytest.approx(d.FIG73_ESTABLECIMIENTO_S, abs=0.5)


@pytest.mark.xfail(
    strict=True,
    reason="el modelo lineal da el primer máximo de la figura 72 (0.83 a 1.0 s), no el de la "
    "73 (1.02 a 1.1 s); su pico de 1.04 cae en 2.97 s y no en 2.1 s, y el establecimiento es "
    "de 4.6 s. La figura 73 no concuerda con la 72 y la tesis no dice qué modelo simuló XMLLAB",
)
def test_lineal_como_figura73(pi_tesis_lineal):
    _como_figura73(pi_tesis_lineal)


@pytest.mark.xfail(
    strict=True,
    reason="con la zona muerta de 0.1 V el PI arranca tarde y la integral acumulada da un pico "
    "de 1.15 en 2.11 s y establecimiento de 6.3 s; la figura 73 sube a 1.0 en 1 s y no pasa de "
    "1.06. La tesis no dice que la figura 73 lleve la zona muerta",
)
def test_no_lineal_como_figura73(pi_tesis_no_lineal):
    _como_figura73(pi_tesis_no_lineal)


@pytest.mark.xfail(
    strict=True,
    reason="el servo real (figura 71) sube hasta 1.4. Con el contador de la tesis dentro del "
    "lazo (firmware, tests/test_wasm.py) la medida llega a 1.20, un conteo de 0.2 V sobre el "
    "pico de 1.15 de la planta, y no a 1.4: el contador explica una parte y falta otra causa",
)
def test_no_lineal_pico_como_figura71(pi_tesis_no_lineal):
    met = metricas_escalon(pi_tesis_no_lineal.t, pi_tesis_no_lineal.y, 1.0)
    assert met.pico == pytest.approx(d.FIG71_PICO, abs=0.1)


def test_metricas_casos_limite():
    t = np.linspace(0, 1, 11)
    assert metricas_escalon(t, np.ones(11), 1.0).establecimiento == 0.0
    assert metricas_escalon(t, np.zeros(11), 1.0).establecimiento == float("inf")
