"""Motor DC con freno: ajuste a la ec. (7), freno de la ec. (8) y codificador incremental."""

import math

import numpy as np
import pytest

from labremoto import datos_tesis as d
from labremoto import modelos as m
from labremoto import motor as mo
from labremoto.pid import PIDDiscreto
from labremoto.planta import PLANTAS, crear_planta
from labremoto.simulacion import lazo_abierto, lazo_cerrado, metricas_escalon

FLANCOS = {0.6, 0.7, 0.8, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8}


def _tol5(v):
    return 0.2 + 0.05 * v


def _mag(modelo, f_hz):
    return float(abs(modelo.respuesta(2 * math.pi * f_hz)))


@pytest.fixture(scope="module")
def ajuste():
    return mo.ajustar()


@pytest.fixture(scope="module")
def escalon_motor():
    """Escalón de 1 V a la planta discreta, con retardo, límite de corriente y no linealidades."""
    return lazo_abierto(mo.PlantaMotor(), 1.0, 5.0)


# --- ajuste ----------------------------------------------------------------------------------


def test_ajuste_reproduce_los_parametros_guardados(ajuste):
    p = ajuste.parametros
    for nombre, valor in mo.AJUSTE.items():
        assert getattr(p, nombre) == pytest.approx(valor, rel=1e-5), nombre


def test_calidad_del_ajuste_con_retardo(ajuste):
    """Escalón de 1 V de la ec. (7) durante 5 s: RMS de 0.037 V y R² de 0.9992."""
    assert ajuste.rms < 0.04
    assert ajuste.error_maximo < 0.18
    assert ajuste.r2 > 0.999
    assert ajuste.parametros.retardo == pytest.approx(1 / 13.39, rel=0.2)


def test_sin_retardo_el_motor_no_alcanza_el_pico():
    """Un motor DC no da el cero en +13.39 rad/s de la ec. (7): sin retardo, RMS de 0.20 V."""
    a = mo.ajustar(con_retardo=False)
    assert a.parametros.retardo == 0.0
    assert a.rms > 0.19
    assert a.modelo.max() < 6.1 < a.referencia.max()


def test_ganancia_dc_frente_a_ec7_y_tabla4():
    p = mo.parametros_ajustados()
    k = mo.ganancia_dc(p)
    assert k == pytest.approx(m.servo_velocidad().ganancia_dc(), rel=2e-3)
    pendiente = d.TABLA4_POSITIVA[10][1] / d.TABLA4_POSITIVA[10][0] * m.VOLTIOS_POR_HZ
    assert k == pytest.approx(pendiente, rel=0.05)
    g = mo.funcion_transferencia()
    assert g.ganancia_dc() == pytest.approx(k, rel=1e-9)
    assert len(g.num) == 1 and len(g.den) == 5
    assert mo.funcion_transferencia(p).den == g.den


def test_parametros_sustituibles():
    p = mo.parametros_ajustados(retardo=0.0, imax=3.0)
    assert p.retardo == 0.0 and p.imax == 3.0
    assert p.como_dict()["ka"] == mo.AJUSTE["ka"]
    assert mo.parametros_ajustados().r == mo.RESISTENCIA_OHM


def test_escalon_discreto_frente_a_figura27(escalon_motor, ajuste):
    c = escalon_motor
    met = metricas_escalon(c.t, c.y, final=m.servo_velocidad().ganancia_dc())
    assert met.pico == pytest.approx(d.FIG27_PICO_V, abs=0.3)
    assert met.tiempo_pico == pytest.approx(d.FIG27_TIEMPO_PICO_S, abs=0.1)
    assert c.y[-1] == pytest.approx(d.FIG27_FINAL_V, abs=0.2)
    # La planta discreta (con límite de corriente y retardo entero) sigue al ajuste continuo.
    ref = np.interp(c.t, ajuste.t, ajuste.modelo)
    assert np.max(np.abs(c.y - ref)) < 0.02


def test_tabla5_fuera_de_los_flancos_salvo_dos_filas():
    """30 de 32 filas; en 2.1 y 3.0 Hz el motor cae más rápido que la medida."""
    g = mo.funcion_transferencia()
    fuera = [(f, v) for f, v in d.TABLA5 if f not in FLANCOS]
    malas = [f for f, v in fuera if abs(_mag(g, f) - v) > _tol5(v)]
    assert len(fuera) == 32
    assert malas == [2.1, 3.0]


def test_tabla5_pico_de_resonancia():
    g = mo.funcion_transferencia()
    f = np.linspace(0.5, 1.5, 2001)
    gm = np.abs(g.respuesta(2 * np.pi * f))
    assert f[np.argmax(gm)] == pytest.approx(1.0, abs=0.1)
    assert gm.max() == pytest.approx(11.0, rel=0.10)


# --- freno -----------------------------------------------------------------------------------


@pytest.mark.parametrize("x", [2, 10])
def test_freno_deja_la_velocidad_de_la_ec8_con_2_amperios(x):
    p = mo.PlantaMotor(ts=1e-3)
    p.disturbio = x
    p.aplicar(5.0)
    p.avanzar(40.0)
    assert p.leer() == pytest.approx(m.velocidad_maxima_disturbio(x), rel=2e-3)
    assert p.corriente == pytest.approx(mo.CORRIENTE_MAXIMA_A, rel=1e-3)
    assert p.disturbio == x and p.coeficiente_freno == mo.coeficiente_freno(x)


def test_freno_suave_lo_limita_la_tension():
    """Con x = 1 la entrada saturada no alcanza a pedir 2 A: el tope es de tensión."""
    p = mo.PlantaMotor(ts=1e-3)
    p.disturbio = 1
    p.aplicar(5.0)
    p.avanzar(30.0)
    assert p.leer() == pytest.approx(7.09, rel=2e-3)
    assert p.corriente < 1.0


def test_coeficiente_freno_bordes():
    assert mo.coeficiente_freno(0) == 0.0
    # Con x = 0.2 la ec. (8) da 44 V, más de lo que el motor alcanza: sin freno efectivo.
    assert mo.coeficiente_freno(0.2) == 0.0
    assert 0 < mo.coeficiente_freno(1) < mo.coeficiente_freno(2) < mo.coeficiente_freno(10)
    with pytest.raises(ValueError):
        mo.coeficiente_freno(11)


def test_freno_con_el_pi_de_la_tesis():
    """El PI de la p. 82 recupera 1 V con el freno en 3, pero la carga oscila por más de 10 s.

    Al frenar el eje del motor, el volante de la carga sigue girando contra el resorte, que no
    tiene amortiguamiento (cs = 0): la velocidad de salida llega a ser negativa.
    """
    ts = 1e-3
    pid = PIDDiscreto(**d.PID_VELOCIDAD_TESIS, ts=ts)
    c = lazo_cerrado(crear_planta("motor", ts), pid, 1.0, 40.0, disturbio=(8.0, 3.0))

    def tramo(a, b):
        return c.y[(c.t > a) & (c.t < b)]

    assert np.abs(tramo(7.0, 8.0) - 1).max() < 0.02
    assert tramo(8.0, 9.0).min() < 0
    assert np.abs(tramo(20.0, 25.0) - 1).max() > 0.03
    assert np.abs(tramo(35.0, 40.0) - 1).max() < 0.005


# --- retardo, corriente y codificador --------------------------------------------------------


def test_retardo_de_entrada():
    p = mo.PlantaMotor()
    nd = p.modelo.retardo_muestras
    assert nd == round(mo.AJUSTE["retardo"] / m.PERIODO_MUESTREO_S)
    p.aplicar(1.0)
    p.avanzar(nd * p.periodo)
    assert p.corriente == 0.0
    p.paso()
    assert p.corriente > 0
    q = mo.PlantaMotor(retardo=False)
    q.aplicar(1.0)
    q.paso()
    q.paso()
    assert q.corriente > 0


def test_limite_de_corriente_en_el_arranque():
    p = mo.PlantaMotor(retardo=False)
    p.aplicar(1.8)
    corrientes = []
    for _ in range(3000):
        p.paso()
        corrientes.append(p.corriente)
    assert max(corrientes) <= mo.CORRIENTE_MAXIMA_A + 1e-6
    assert max(corrientes) > 1.99
    p.aplicar(-1.9)
    for _ in range(3000):
        p.paso()
        corrientes.append(p.corriente)
    assert min(corrientes) >= -mo.CORRIENTE_MAXIMA_A - 1e-6


@pytest.mark.parametrize("pulsos", [1024, 256])
def test_codificador_da_500_hz_por_voltio(pulsos):
    p = mo.PlantaMotor(ts=1e-4, pulsos_por_vuelta=pulsos)
    p.aplicar(1.0)
    p.avanzar(12.0)
    subidas, a_prev, v = 0, p.canales()[0], []
    for _ in range(10000):  # 1 s
        p.paso()
        a, _ = p.canales()
        subidas += a and not a_prev
        a_prev = a
        v.append(p.leer())
    esperado = 500 * np.mean(v) * pulsos / mo.PULSOS_REFERENCIA
    assert subidas == pytest.approx(esperado, abs=2)


def test_sentido_y_angulo_en_los_dos_giros():
    """Giro positivo: B va atrás de A; negativo: adelante. El ángulo queda en [0, 2 pi)."""

    def secuencia(u):
        p = mo.PlantaMotor(ts=1e-4, retardo=False)
        p.aplicar(u)
        p.avanzar(3.0)
        estados, angulos = [], []
        for _ in range(2000):
            p.paso()
            angulos.append(p.angulo)
            if not estados or estados[-1] != p.canales():
                estados.append(p.canales())
        return estados, angulos

    adelante, ang = secuencia(1.0)
    atras, ang_neg = secuencia(-1.0)
    orden = [(1, 1), (0, 1), (0, 0), (1, 0)]  # A cae primero tras (1, 1): A adelanta a B
    i = orden.index(adelante[0])
    assert adelante[:4] == [orden[(i + k) % 4] for k in range(4)]
    j = orden.index(atras[0])
    assert atras[:4] == [orden[(j - k) % 4] for k in range(4)]
    for a in (ang, ang_neg):
        assert min(a) >= 0 and max(a) < 2 * math.pi


def test_discreto_y_registro_de_plantas():
    dm = mo.DiscretoMotor.desde(mo.parametros_ajustados(), 1e-3)
    dd = dm.como_dict()
    assert dd["retardo_muestras"] == 86 and len(dd["A"]) == 4
    assert "motor" in PLANTAS
    assert isinstance(crear_planta("motor"), mo.PlantaMotor)
    with pytest.raises(ValueError):
        crear_planta("motor").avanzar(1.5 * m.PERIODO_MUESTREO_S)
    sin = mo.escalon_continuo(mo.parametros_ajustados(), np.linspace(0, 1, 11), con_retardo=False)
    assert sin[1] > 0
