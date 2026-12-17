"""Arduino Uno simulado con AVR8js cerrando el lazo con el servo en JavaScript.

Corre en node lo mismo que la pestaña Microcontrolador de la página: el
firmware web/firmware/uno.hex (pio run -e uno), el bundle vendorizado de
avr8js y la planta de web/js/avr_lazo.js conectada a los pines, con el motor
físico (por defecto) o con el modelo identificado de la ec. (7).
"""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
HEX_COMPILADO = RAIZ / "firmware" / ".pio" / "build" / "uno" / "firmware.hex"


def correr(segundos, orden=None, modelo="motor"):
    args = [NODE, str(RAIZ / "tests" / "js" / "avr_lazo.js"), str(segundos), orden or "-", modelo]
    return json.loads(subprocess.run(args, capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(NODE is None, reason="node no está instalado")
def test_lazo_cerrado_en_el_uno_con_el_modelo_identificado():
    d = correr(6, modelo="ident")
    assert d["modelo"] == "ident"
    assert d["lineas"][0].startswith("LISTO labremoto-control uno")
    filas = [s.split()[1:] for s in d["lineas"] if s.startswith("M ")]
    m = np.array([[float(x) for x in f] for f in filas])
    t, y = m[:, 0], m[:, 2]
    assert len(m) >= 290  # una muestra cada 20 ms
    assert abs(y[t >= 5000].mean() - 1.0) <= 0.05
    v = np.array(d["velocidad"])
    # Fase no mínima de la ec. (7): la velocidad del servo arranca negativa.
    assert v[v[:, 0] < 0.6, 1].min() < -0.05
    assert abs(v[v[:, 0] >= 5, 1].mean() - 1.0) <= 0.05


@pytest.mark.skipif(NODE is None, reason="node no está instalado")
def test_lazo_cerrado_en_el_uno_con_el_motor():
    """El Uno cuenta los pulsos del codificador de 1024 pulsos del motor físico."""
    d = correr(8)
    assert d["modelo"] == "motor"
    filas = [s.split()[1:] for s in d["lineas"] if s.startswith("M ")]
    m = np.array([[float(x) for x in f] for f in filas])
    assert abs(m[m[:, 0] >= 7000, 2].mean() - 1.0) <= 0.05
    v = np.array(d["velocidad"])
    # El retardo de entrada del motor deja la velocidad en cero los primeros 80 ms;
    # después el motor se mueve (primero hacia atrás, por los -10 V del PWM al arrancar).
    assert np.all(v[v[:, 0] < 0.08, 1] == 0.0)
    assert np.abs(v[(v[:, 0] > 0.1) & (v[:, 0] < 0.5), 1]).max() > 0.1
    assert abs(v[v[:, 0] >= 7, 1].mean() - 1.0) <= 0.05
    assert np.abs(v[:, 3]).max() <= 2.0 + 1e-6


@pytest.mark.skipif(NODE is None, reason="node no está instalado")
def test_tiempos_del_uno():
    d = correr(2, "TIEMPOS?")
    t = next(s for s in d["lineas"] if s.startswith("T "))
    campos = dict(x.split("=") for x in t.split()[1:])
    assert float(campos["trabajo_max_us"]) < 1000  # cabe en Ts = 1 ms
    assert campos["vencidos"] == "0" and campos["errores_cuad"] == "0"


@pytest.mark.skipif(not HEX_COMPILADO.exists(), reason="falta pio run -e uno")
def test_hex_de_la_pagina_al_dia():
    web = (RAIZ / "web" / "firmware" / "uno.hex").read_text(encoding="ascii")
    assert web == HEX_COMPILADO.read_text(encoding="ascii")
    js = (RAIZ / "web" / "firmware" / "uno_hex.js").read_text(encoding="ascii")
    assert json.dumps(web) in js
