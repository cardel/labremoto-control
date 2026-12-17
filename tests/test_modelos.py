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


# Las filas de la tabla 5 en las que la ec. (7) no cumple el criterio de dentro_de_tabla5:
# los dos lados de la resonancia. Se fija el conjunto exacto para que cualquier cambio se vea.
FALLAN_EC7_TABLA5 = [0.6, 0.7, 0.8, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6]


def filas_fuera(modelo):
    return [f for f, v in d.TABLA5 if not d.dentro_de_tabla5(mag(modelo, f), v)]


def test_tabla5_ec7_cumple_34_de_43_filas():
    """Tabla 5 (p. 38), con la frecuencia leída en Hz como en la figura 29 (p. 39)."""
    assert len(d.TABLA5) == 43
    assert filas_fuera(m.servo_velocidad()) == FALLAN_EC7_TABLA5


def test_criterio_de_la_tabla5_no_deja_pasar_una_salida_nula():
    assert not d.dentro_de_tabla5(0.0, 0.2)
    assert not d.dentro_de_tabla5(0.04, 0.1)
    assert d.dentro_de_tabla5(0.15, 0.2) and not d.dentro_de_tabla5(0.31, 0.2)
    assert d.dentro_de_tabla5(0.19, 0.0) and not d.dentro_de_tabla5(0.21, 0.0)
    assert d.dentro_de_tabla5(5.4, 5.0) and not d.dentro_de_tabla5(5.5, 5.0)


def test_tabla5_pico_de_resonancia():
    g = m.servo_velocidad()
    f = np.linspace(0.5, 1.5, 2001)
    gm = np.abs(g.respuesta(2 * np.pi * f))
    f_tabla, v_tabla = max(d.TABLA5, key=lambda fila: fila[1])
    assert f[np.argmax(gm)] == pytest.approx(f_tabla, abs=0.1)
    assert gm.max() == pytest.approx(v_tabla, rel=0.10)
    # El máximo de |G| cae en 1.010 Hz y vale 11.55 V; 1.03 Hz es la parte imaginaria del polo.
    assert f[np.argmax(gm)] == pytest.approx(1.010, abs=1e-3)
    assert gm.max() == pytest.approx(11.55, abs=0.01)


@pytest.mark.xfail(
    strict=True,
    reason="la resonancia medida es más angosta y asimétrica que la del modelo (7): 9.8 V en "
    "0.9 Hz y 6.4 V en 1.1 Hz, frente a 9.5 V en las dos. Con 1 Vpp la velocidad cambia de "
    "sentido en cada ciclo y en el escalón que ajustó IDENT no: holgura del reductor, "
    "rozamiento seco y el detector de sentido con el FFD (p. 64) solo intervienen en la "
    "prueba senoidal. Causa no establecida",
)
def test_tabla5_todas_las_filas():
    assert filas_fuera(m.servo_velocidad()) == []


# --- disturbio (tabla 6, ec. 8 y 9) ----------------------------------------------------------


def test_ecuacion8_frente_a_tabla6():
    """La tesis ajusta una sola curva a dos columnas asimétricas.

    El error relativo máximo frente a las dos columnas es de 16.9 % (x = 10). Con 5 % de
    lectura sobre la columna más baja y la más alta de cada fila, la ec. (8) queda fuera en
    x = 3, 9 y 10.
    """
    errores, fuera = [], []
    for (x, vp), (_, vn) in zip(d.TABLA6_POSITIVA, d.TABLA6_NEGATIVA, strict=True):
        e = m.velocidad_maxima_disturbio(x, 1)
        assert m.velocidad_maxima_disturbio(x, -1) == -e
        errores += [abs(e - vp) / vp, abs(e + vn) / abs(vn)]
        bajo, alto = sorted((vp, abs(vn)))
        if not 0.95 * bajo <= e <= 1.05 * alto:
            fuera.append(x)
    assert max(errores) == pytest.approx(0.169, abs=5e-4)
    assert fuera == [3, 9, 10]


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


def filas_tabla7_fuera(modelo, desde=0.0, hasta=math.inf):
    return [
        f for f, v in d.TABLA7 if desde <= f <= hasta and not d.dentro_de_tabla7(mag(modelo, f), v)
    ]


def test_tabla7_hasta_1800hz_con_componentes():
    """Tabla 7 (p. 43) frente al filtro de la figura 32, hasta 1.8 kHz.

    Falla solo 800 Hz: la medida da 0.94 en 800 Hz y 0.95 en 1 kHz, y ningún Butterworth
    sube entre las dos frecuencias.
    """
    assert filas_tabla7_fuera(m.filtro_componentes(), hasta=1800) == [800.0]


@pytest.mark.xfail(
    strict=True,
    reason="de 2 a 2.7 kHz la medida queda por encima del Butterworth (0.75 frente a 0.56 en "
    "2.2 kHz) y entre 3.0 y 3.3 kHz cae de 0.5 a 0.11, unos 300 dB por década, que ningún "
    "filtro lineal de orden 4 da: error de medición o de transcripción probable en 3 kHz. "
    "Desde 3.3 kHz se queda en 0.1, que parece el piso de la medición",
)
def test_tabla7_desde_2khz_con_componentes():
    assert filas_tabla7_fuera(m.filtro_componentes(), desde=2000) == []


def test_tabla7_cae_300_db_por_decada_entre_3_y_3_3_khz():
    t7 = dict(d.TABLA7)
    pendiente = 20 * math.log10(t7[3000.0] / t7[3300.0]) / math.log10(3300 / 3000)
    assert pendiente == pytest.approx(318, abs=1)


@pytest.mark.xfail(
    strict=True,
    reason="la ec. (10) impresa tiene cuatro polos reales y vale 0.64 en 500 Hz; no reproduce "
    "ni la tabla 7 ni los componentes de la figura 32",
)
def test_tabla7_con_ecuacion10():
    assert filas_tabla7_fuera(m.filtro_ec10(), hasta=1800) == []
