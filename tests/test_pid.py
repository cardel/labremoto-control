"""PID discreto: forma, derivada filtrada y antiwindup."""

import numpy as np
import pytest

from labremoto import PIDDiscreto


def test_proporcional_e_integral():
    c = PIDDiscreto(kp=2.0, ki=10.0, ts=0.1)
    assert c.paso(1.0, 0.0) == pytest.approx(2.0 + 1.0)
    assert c.paso(1.0, 0.0) == pytest.approx(2.0 + 2.0)


def test_derivada_pura_y_filtrada():
    c = PIDDiscreto(kp=0.0, ki=0.0, kd=1.0, ts=0.1)
    assert c.paso(0.0, 0.0) == 0.0
    assert c.paso(1.0, 0.0) == pytest.approx(10.0)
    f = PIDDiscreto(kp=0.0, ki=0.0, kd=1.0, ts=0.1, tf=0.1)
    f.paso(0.0, 0.0)
    assert f.paso(1.0, 0.0) == pytest.approx(5.0)
    assert f.paso(1.0, 0.0) == pytest.approx(2.5)


@pytest.mark.parametrize("signo", [1.0, -1.0])
def test_antiwindup_congela_la_integral(signo):
    c = PIDDiscreto(kp=0.0, ki=100.0, ts=0.1, u_min=-1.0, u_max=1.0)
    for _ in range(50):
        u = c.paso(signo, 0.0)
    assert u == signo
    # La integral no acumuló nada mientras la salida estaba saturada, así que al
    # invertir el error la acción cambia de lado en la primera muestra.
    assert c._i == 0.0
    assert c.paso(-signo, 0.0) == -signo


def test_saturado_pero_error_hacia_adentro_si_integra():
    c = PIDDiscreto(kp=1.0, ki=1.0, ts=0.1, u_min=-1.0, u_max=1.0)
    c._i = 5.0
    c._e_ant = -0.5
    assert c.paso(0.0, 0.5) == 1.0
    assert c._i == pytest.approx(5.0 - 0.05)
    c2 = PIDDiscreto(kp=1.0, ki=1.0, ts=0.1, u_min=-1.0, u_max=1.0)
    c2._i = -5.0
    c2._e_ant = 0.5
    assert c2.paso(0.5, 0.0) == -1.0
    assert c2._i == pytest.approx(-5.0 + 0.05)


def test_reiniciar():
    c = PIDDiscreto(kp=1.0, ki=1.0, kd=1.0, ts=0.1)
    c.paso(1.0, 0.0)
    c.reiniciar()
    assert (c._i, c._d, c._e_ant) == (0.0, 0.0, None)


def test_equivalente_continuo():
    c = PIDDiscreto(kp=2.0, ki=3.0, kd=0.5, tf=0.01)
    w = np.array([0.1, 10.0, 1000.0])
    s = 1j * w
    esperado = 2.0 + 3.0 / s + 0.5 * s / (0.01 * s + 1)
    assert np.allclose(c.tf_continua()(s), esperado)
    pi = PIDDiscreto(kp=0.03, ki=0.25)
    assert np.allclose(pi.tf_continua()(s), 0.03 + 0.25 / s)
