"""El WebAssembly de la página corre el mismo lazo que el firmware de PC.

web/wasm/labservo.js se compila desde firmware/lib con Emscripten
(scripts/compilar_wasm.sh). Cada escenario se corre con node sobre ese
archivo y con el ejecutable nativo `pio run -e native_escenario`; las
muestras tienen que coincidir hasta 1e-9.
"""

import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
NATIVO = RAIZ / "firmware" / ".pio" / "build" / "native_escenario" / "program"
WASM = RAIZ / "web" / "wasm" / "labservo.js"

# kp ki kd ref modo medida ventana_us duracion cada t_dist x_dist
ESCENARIOS = {
    "velocidad_tesis_100hz": "0.03 0.25 0 1 1 0 10000 6 33 0 0",
    "velocidad_tesis_1hz": "0.03 0.25 0 1 1 0 1000000 6 33 0 0",
    "velocidad_cuadratura": "0.03 0.25 0 1 1 1 10000 6 33 0 0",
    "velocidad_ideal_freno": "0.03 0.25 0.001 3 1 2 10000 10 33 5 6",
    "posicion_tesis_freno": "0.2 0 0 5 2 0 10000 15 100 1 6",
    "lazo_abierto": "0 0 0 1.5 0 2 10000 3 33 0 0",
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


def test_wasm_versionado():
    texto = WASM.read_text(encoding="utf-8")
    assert "crearLabServo" in texto and "_lab_simular" in texto
