"""Discretización y comportamiento de las plantas simuladas."""

import math

import numpy as np
import pytest

from labremoto import modelos as m
from labremoto.planta import ModeloDiscreto, Planta, PlantaSimulada, crear_planta
from labremoto.simulacion import lazo_abierto


@pytest.mark.parametrize("modelo", [m.servo_velocidad(), m.filtro_componentes(), m.filtro_ec10()])
def test_discreto_conserva_ganancia_dc(modelo):
    d = ModeloDiscreto.desde_continuo(modelo, m.PERIODO_MUESTREO_S)
    assert d.ganancia_dc() == pytest.approx(modelo.ganancia_dc(), rel=1e-9)
    assert d.orden == len(modelo.den) - 1
    assert d.como_dict()["ts"] == m.PERIODO_MUESTREO_S


@pytest.mark.parametrize(
    ("modelo", "w"), [(m.servo_velocidad(), 6.5), (m.filtro_componentes(), 2 * math.pi * 1500)]
)
def test_discreto_conserva_respuesta_en_frecuencia(modelo, w):
    """El retenedor agrega medio periodo de retardo; el resto crece con (w Ts)^2.

    En 1.5 kHz la diferencia es 0.3 %.
    """
    d = ModeloDiscreto.desde_continuo(modelo, m.PERIODO_MUESTREO_S)
    z = np.exp(1j * w * d.ts)
    A, B, C = np.array(d.A), np.array(d.B), np.array(d.C)
    hd = C @ np.linalg.solve(z * np.eye(d.orden) - A, B) + d.D
    hc = modelo.respuesta(w) * np.exp(-1j * w * d.ts / 2)
    assert abs(hd - hc) / abs(hc) < 1e-2


def test_planta_es_abstracta():
    with pytest.raises(TypeError):
        Planta()


def test_avanzar_pide_multiplos_del_periodo():
    p = crear_planta("filtro")
    p.aplicar(1.0)
    p.avanzar(10 * p.periodo)
    assert p.leer() > 0
    with pytest.raises(ValueError):
        p.avanzar(1.5 * p.periodo)
    with pytest.raises(ValueError):
        p.avanzar(0.0)


def test_zona_muerta_en_la_planta():
    p = crear_planta("servo_velocidad")
    p.aplicar(0.09)
    p.avanzar(1000 * p.periodo)
    assert p.leer() == 0.0


def test_filtro_sin_freno_y_con_recorte_de_salida():
    p = crear_planta("filtro")
    with pytest.raises(ValueError):
        p.disturbio = 3
    c = lazo_abierto(p, 20.0, 0.003)
    assert c.y.max() == m.RANGO_DAQ_V[1]


def test_freno_limita_la_velocidad():
    p = crear_planta("servo_velocidad", ts=1e-3)
    p.disturbio = 2
    p.aplicar(1.0)
    y = []
    for _ in range(3000):
        p.avanzar(p.periodo)
        y.append(p.leer())
    assert max(y) == pytest.approx(m.velocidad_maxima_disturbio(2))
    p.reiniciar()
    assert p.disturbio == 0.0


def test_posicion_integra_la_velocidad():
    ts = 1e-3
    v = lazo_abierto(crear_planta("servo_velocidad", ts), 1.0, 4.0)
    p = lazo_abierto(crear_planta("servo_posicion", ts), 1.0, 4.0)
    integral = np.concatenate(([0.0], np.cumsum(v.y[:-1]) * ts))
    assert np.allclose(p.y, integral, atol=1e-12)


def test_planta_desconocida():
    with pytest.raises(ValueError):
        crear_planta("tanque")


def test_planta_sin_entrada_estatica():
    d = ModeloDiscreto.desde_continuo(m.servo_velocidad(), 1e-3)
    p = PlantaSimulada(d)
    p.aplicar(0.05)
    p.avanzar(0.5)
    assert p.leer() != 0.0
