"""El WebAssembly de la página corre el mismo lazo que el firmware de PC.

web/wasm/labservo.js se compila desde firmware/lib con Emscripten
(scripts/compilar_wasm.sh). Cada escenario se corre con node sobre ese
archivo y con el ejecutable nativo `pio run -e native_escenario`; las
muestras tienen que coincidir hasta 1e-9. El motor físico se compara además
con ``labremoto.motor.PlantaMotor``.
"""

import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from labremoto.motor import PlantaMotor

RAIZ = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
NATIVO = RAIZ / "firmware" / ".pio" / "build" / "native_escenario" / "program"
WASM = RAIZ / "web" / "wasm" / "labservo.js"

# kp ki kd ref modo medida ventana_us duracion cada t_dist x_dist modelo pulsos retardo_motor
ESCENARIOS = {
    "velocidad_tesis_100hz": "0.03 0.25 0 1 1 0 10000 6 33 0 0 0 1024 1",
    "velocidad_tesis_1hz": "0.03 0.25 0 1 1 0 1000000 6 33 0 0 0 1024 1",
    "velocidad_cuadratura": "0.03 0.25 0 1 1 1 10000 6 33 0 0 0 1024 1",
    "velocidad_ideal_freno": "0.03 0.25 0.001 3 1 2 10000 10 33 5 6 0 1024 1",
    "posicion_tesis_freno": "0.2 0 0 5 2 0 10000 15 100 1 6 0 1024 1",
    "lazo_abierto": "0 0 0 1.5 0 2 10000 3 33 0 0 0 1024 1",
    "motor_tesis_freno": "0.03 0.25 0 1 1 0 10000 10 33 5 6 1 1024 1",
    "motor_cuadratura_256": "0.03 0.25 0 1 1 1 10000 6 33 0 0 1 256 1",
    "motor_ideal_sin_retardo": "0.03 0.25 0 1 1 2 10000 6 33 0 0 1 1024 0",
    "motor_posicion_freno": "0.2 0 0 5 2 0 10000 15 100 1 6 1 1024 1",
    "motor_lazo_abierto_freno": "0 0 0 1.8 0 2 10000 4 33 2 4 1 1024 1",
}


def correr(orden):
    salida = subprocess.run(orden, capture_output=True, text=True, check=True).stdout
    return np.loadtxt(salida.splitlines(), ndmin=2)


@pytest.mark.skipif(NODE is None, reason="node no está instalado")
@pytest.mark.skipif(not NATIVO.exists(), reason="falta pio run -e native_escenario")
@pytest.mark.parametrize("nombre", sorted(ESCENARIOS))
def test_wasm_igual_al_nativo(nombre):
    args = ESCENARIOS[nombre].split()
    w = correr([NODE, str(RAIZ / "tests" / "js" / "escenario_wasm.js"), *args])
    n = correr([str(NATIVO), *args])
    assert w.shape == n.shape and w.shape[0] > 50
    assert np.max(np.abs(w - n)) <= 1e-9
    # La corrida no es trivial: la salida se mueve.
    assert np.ptp(n[:, 2]) > 0.1
    # Solo el motor tiene corriente.
    assert (np.ptp(n[:, 5]) > 0.1) == (args[11] == "1")


def test_wasm_versionado():
    texto = WASM.read_text(encoding="utf-8")
    assert "crearLabServo" in texto and "_lab_simular" in texto


@pytest.mark.skipif(not NATIVO.exists(), reason="falta pio run -e native_escenario")
@pytest.mark.parametrize("retardo", [1, 0])
def test_motor_del_firmware_igual_a_python(retardo):
    """Lazo abierto con escalón de 1.8 V y freno 4 desde 2 s: velocidad y corriente."""
    args = f"0 0 0 1.8 0 2 10000 4 1 2 4 1 1024 {retardo}".split()
    n = correr([str(NATIVO), *args])
    p = PlantaMotor(retardo=bool(retardo))
    k_freno = round(2 / p.periodo)
    v, i = np.empty(len(n)), np.empty(len(n))
    for k in range(len(n)):
        if k == k_freno:
            p.disturbio = 4
        v[k], i[k] = p.leer(), p.corriente
        p.aplicar(1.8)
        p.paso()
    assert np.max(np.abs(n[:, 4] - v)) <= 1e-9
    assert np.max(np.abs(n[:, 5] - i)) <= 1e-9
    assert i.max() == pytest.approx(2.0, abs=1e-3)  # el freno lleva la corriente al límite


@pytest.mark.skipif(not NATIVO.exists(), reason="falta pio run -e native_escenario")
def test_contador_de_la_tesis_en_el_lazo_no_da_el_pico_de_la_figura71():
    """Causa probable del xfail de la figura 71 (tests/test_pid_tesis.py), comprobada.

    El PI de la p. 82 sobre la ec. (7) con zona muerta, medido con el contador de la tesis
    (ventana de 10 ms): la medida sube a 1.20, un conteo de 0.2 V sobre el pico de 1.15 de la
    planta. La figura 71 llega a 1.4.
    """
    base = "0.03 0.25 0 1 1 {} 10000 10 33 0 0 0 1024 1"
    ideal = correr([str(NATIVO), *base.format(2).split()])
    tesis = correr([str(NATIVO), *base.format(0).split()])
    assert ideal[:, 2].max() == pytest.approx(1.153, abs=1e-3)
    assert tesis[:, 4].max() == pytest.approx(1.153, abs=1e-3)  # la planta no cambia
    assert tesis[:, 2].max() == pytest.approx(1.2, abs=1e-6)
    assert tesis[:, 2].max() < 1.4 - 0.1
