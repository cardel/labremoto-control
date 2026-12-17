"""Modelos continuos frente a lo que informa la tesis.

Las tolerancias salen de la resolución de la medición: el contador de flancos
refresca a 100 Hz y avanza a saltos de 0.2 V (p. 63), y las lecturas de figuras
se hacen a ojo sobre imágenes de baja resolución. Donde el modelo no reproduce
el dato, la prueba queda marcada como xfail estricto con la causa probable.
"""

import math

import numpy as np
import pytest

from labremoto import datos_tesis as d
from labremoto import modelos as m
from labremoto.simulacion import metricas_escalon

UN_CONTEO_V = 0.2


def mag(modelo, f_hz):
    return float(abs(modelo.respuesta(2 * math.pi * f_hz)))


# --- servo: coeficientes y estructura -------------------------------------------------------


def test_servo_coeficientes_ec7():
    g = m.servo_velocidad()
    assert g.num == (6.027e-15, -68.42, 916.1)
    assert g.den == (1.0, 6.187, 50.33, 188.9)
    assert g.pagina.startswith("p. 37")


def test_servo_polos_y_cero_de_fase_no_minima():
    polos = np.roots(m.SERVO_DEN)
    par = polos[np.abs(polos.imag) > 0]
    assert np.allclose(np.abs(par), 6.524, atol=1e-3)
    assert np.isclose(polos[np.abs(polos.imag) == 0][0].real, -4.438, atol=1e-3)
    ceros = np.roots(m.SERVO_NUM[1:])
    assert np.isclose(ceros[0], 916.1 / 68.42)


def test_termino_cuadratico_del_numerador_es_despreciable():
    g = m.servo_velocidad()
    sin = m.ModeloContinuo("x", m.SERVO_NUM[1:], m.SERVO_DEN, "")
    w = np.logspace(-2, 4, 50)
    assert np.max(np.abs(g.respuesta(w) - sin.respuesta(w))) < 1e-9


def test_ganancia_dc_frente_a_tabla4():
    """Pendiente de la tabla 4 (p. 35) en el rango lineal, con V = f/500 (p. 63)."""
    pos = np.array(d.TABLA4_POSITIVA)
    sel = (pos[:, 0] >= m.RANGO_LINEAL_V[0]) & (pos[:, 0] <= m.RANGO_LINEAL_V[1])
    pendiente = np.polyfit(pos[sel, 0], pos[sel, 1] * m.VOLTIOS_POR_HZ, 1)[0]
    assert pendiente == pytest.approx(m.servo_velocidad().ganancia_dc(), rel=0.05)


def test_tf_de_python_control_coincide():
    g = m.servo_velocidad()
    w = np.array([0.5, 6.0, 30.0])
    assert np.allclose(g.tf()(1j * w), g.respuesta(w))
    assert m.servo_posicion().den[-1] == 0.0


# --- servo: escalón (figura 27) --------------------------------------------------------------


def test_escalon_frente_a_figura27(escalon_servo):
    """Pico, tiempo de pico y valor final leídos de la figura 27 (p. 37)."""
    c = escalon_servo
    met = metricas_escalon(c.t, c.y, final=m.servo_velocidad().ganancia_dc())
    assert met.pico == pytest.approx(d.FIG27_PICO_V, abs=0.3)
    assert met.tiempo_pico == pytest.approx(d.FIG27_TIEMPO_PICO_S, abs=0.1)
    assert c.y[-1] == pytest.approx(d.FIG27_FINAL_V, abs=0.2)


# --- servo: respuesta en frecuencia (tabla 5) ------------------------------------------------


def _tol5(v):
    return UN_CONTEO_V + 0.05 * v


FLANCOS = {0.6, 0.7, 0.8, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8}


def test_tabla5_fuera_de_los_flancos_de_la_resonancia():
    """Tabla 5 (p. 38), con la frecuencia leída en Hz como en la figura 29 (p. 39)."""
    g = m.servo_velocidad()
    for f, v in d.TABLA5:
        if f not in FLANCOS:
            assert abs(mag(g, f) - v) <= _tol5(v), f


def test_tabla5_pico_de_resonancia():
    g = m.servo_velocidad()
    f = np.linspace(0.5, 1.5, 2001)
    gm = np.abs(g.respuesta(2 * np.pi * f))
    f_tabla, v_tabla = max(d.TABLA5, key=lambda fila: fila[1])
    assert f[np.argmax(gm)] == pytest.approx(f_tabla, abs=0.1)
    assert gm.max() == pytest.approx(v_tabla, rel=0.10)


@pytest.mark.xfail(
    strict=True,
    reason="la resonancia medida es más angosta que la del modelo (7): 6.4 V frente a 9.5 V "
    "en 1.1 Hz; IDENT ajustó un escalón de 5 s cuantizado a 0.2 V",
)
def test_tabla5_flancos_de_la_resonancia():
    g = m.servo_velocidad()
    for f, v in d.TABLA5:
        if f in FLANCOS:
            assert abs(mag(g, f) - v) <= _tol5(v), f


# --- disturbio (tabla 6, ec. 8 y 9) ----------------------------------------------------------


def test_ecuacion8_frente_a_tabla6():
    """La tesis ajusta una sola curva a dos columnas asimétricas; el error llega al 17 %."""
    for (x, vp), (_, vn) in zip(d.TABLA6_POSITIVA, d.TABLA6_NEGATIVA, strict=True):
        assert m.velocidad_maxima_disturbio(x, 1) == pytest.approx(vp, rel=0.20)
        assert m.velocidad_maxima_disturbio(x, -1) == pytest.approx(vn, rel=0.20)


def test_disturbio_bordes():
    assert m.velocidad_maxima_disturbio(0) == math.inf
    assert m.velocidad_maxima_disturbio(0, -1) == -math.inf
    with pytest.raises(ValueError):
        m.velocidad_maxima_disturbio(11)
    with pytest.raises(ValueError):
        m.velocidad_maxima_disturbio(-1)


# --- no linealidades y codificador -----------------------------------------------------------


def test_zona_muerta_y_saturacion():
    assert m.zona_muerta(0.099) == 0.0
    assert m.zona_muerta(-0.05) == 0.0
    assert m.zona_muerta(0.1) == 0.1
    assert m.zona_muerta(-0.3) == -0.3
    assert m.saturacion_servo(3.0) == 1.8
    assert m.saturacion_servo(-3.0) == -1.9
    assert m.no_linealidad_servo(0.05) == 0.0
    assert m.no_linealidad_servo(2.5) == 1.8


def test_codificador():
    assert m.frecuencia_a_voltaje(4591.4) == pytest.approx(9.18, abs=0.01)
    assert m.velocidad_medida(0.0) == 0.0
    assert m.velocidad_medida(0.3) == pytest.approx(0.2)
    assert m.velocidad_medida(-4.85) == pytest.approx(-4.8)
    assert m.velocidad_medida(0.19) == 0.0


# --- filtro ----------------------------------------------------------------------------------


def test_componentes_dan_butterworth_de_2khz():
    """Figura 32 (p. 41): cada etapa Sallen-Key con f0 y Q de un Butterworth de orden 4."""
    c = m.COMPONENTES_FILTRO
    f1, q1 = m.frecuencia_y_q(*m.etapa_sallen_key(c["R11"], c["R12"], c["C11"], c["C12"])[:2])
    f2, q2 = m.frecuencia_y_q(*m.etapa_sallen_key(c["R21"], c["R22"], c["C21"], c["C22"])[:2])
    assert f1 == pytest.approx(2000, rel=0.01)
    assert f2 == pytest.approx(2000, rel=0.01)
    assert q1 == pytest.approx(1 / (2 * math.cos(3 * math.pi / 8)), rel=0.01)
    assert q2 == pytest.approx(1 / (2 * math.cos(math.pi / 8)), rel=0.01)
    assert mag(m.filtro_componentes(), 1990) == pytest.approx(1 / math.sqrt(2), abs=0.01)


def test_filtro_con_componentes_propios():
    c = dict(m.COMPONENTES_FILTRO, R11=2 * m.COMPONENTES_FILTRO["R11"])
    assert m.filtro_componentes(c).den != m.filtro_componentes().den


def test_ec10_coeficientes_y_polos_reales():
    f = m.filtro_ec10()
    assert f.ganancia_dc() == pytest.approx(1.0)
    polos = np.roots(f.den)
    assert np.all(np.abs(polos.imag) < 1e-6)
    assert np.sort(np.abs(polos)) / (2 * np.pi) == pytest.approx(
        [644.3, 874.2, 1608.7, 2064.7], rel=1e-3
    )
    # El coeficiente de s^3 coincide con el de los componentes; los demás no.
    comp = m.filtro_componentes()
    assert f.den[1] / f.den[0] == pytest.approx(comp.den[1], rel=0.01)


def test_tabla7_hasta_1800hz_con_componentes():
    """Tabla 7 (p. 43) frente al filtro de la figura 32, hasta 1.8 kHz."""
    for f, v in d.TABLA7:
        if f <= 1800:
            assert abs(mag(m.filtro_componentes(), f) - v) <= 0.06, f


@pytest.mark.xfail(
    strict=True,
    reason="por encima de 2 kHz la tabla 7 cae más despacio que un Butterworth de orden 4 "
    "(0.5 frente a 0.19 en 3 kHz) y se queda en 0.1 desde 3.3 kHz; piso de medición probable",
)
def test_tabla7_desde_2khz_con_componentes():
    for f, v in d.TABLA7:
        if f >= 2000:
            assert abs(mag(m.filtro_componentes(), f) - v) <= 0.06, f


@pytest.mark.xfail(
    strict=True,
    reason="la ec. (10) impresa tiene cuatro polos reales y vale 0.64 en 500 Hz; no reproduce "
    "ni la tabla 7 ni los componentes de la figura 32",
)
def test_tabla7_con_ecuacion10():
    for f, v in d.TABLA7:
        if f <= 1800:
            assert abs(mag(m.filtro_ec10(), f) - v) <= 0.06, f
