"""El firmware usa los coeficientes discretos que exporta Python.

La cadena es src/labremoto -> web/modelos.json (test_web.py comprueba que el
archivo está al día) -> firmware/lib/labcore/src/modelo_servo_generado.h y
modelo_motor_generado.h. Si alguien cambia un modelo y no regenera los
encabezados, estas pruebas fallan.
"""

import importlib.util
import json
import re
from pathlib import Path

import pytest

from labremoto import modelos, motor
from labremoto.planta import ModeloDiscreto

RAIZ = Path(__file__).resolve().parents[1]


def _aprox(valor):
    """scipy puede discretizar con un bit de diferencia según la plataforma."""
    return pytest.approx(valor, rel=1e-12, abs=1e-18)


GUION = RAIZ / "scripts" / "generar_modelo_firmware.py"
ENCABEZADO = RAIZ / "firmware" / "lib" / "labcore" / "src" / "modelo_servo_generado.h"
ENCABEZADO_MOTOR = ENCABEZADO.with_name("modelo_motor_generado.h")


def _arreglo(texto, nombre):
    bloque = re.search(rf"{nombre}\[[^=]*= \{{(.*?)\}};", texto, re.S).group(1)
    return [float(x) for x in re.findall(r"-?\d[\d.e+-]*", bloque.replace("{", " "))]


def _generador():
    spec = importlib.util.spec_from_file_location("generar_modelo_firmware", GUION)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_encabezados_al_dia():
    gen = _generador()
    datos = json.loads((RAIZ / "web" / "modelos.json").read_text(encoding="utf-8"))
    assert ENCABEZADO.read_text(encoding="utf-8") == gen.generar(datos)
    assert ENCABEZADO_MOTOR.read_text(encoding="utf-8") == gen.generar_motor(datos)


def test_comprobar_detecta_desincronizacion(tmp_path, monkeypatch, capsys):
    gen = _generador()
    falso = tmp_path / "modelo.h"
    falso.write_text("// otro modelo\n", encoding="utf-8")
    monkeypatch.setattr(gen, "DESTINO", falso)
    monkeypatch.setattr(gen, "DESTINO_MOTOR", tmp_path / "motor.h")
    monkeypatch.setattr(gen, "RAIZ", tmp_path)
    monkeypatch.setattr("sys.argv", ["generar", "--comprobar"])
    assert gen.main() == 1
    monkeypatch.setattr("sys.argv", ["generar"])
    assert gen.main() == 0
    monkeypatch.setattr("sys.argv", ["generar", "--comprobar"])
    assert gen.main() == 0
    assert "al día" in capsys.readouterr().out


def test_coeficientes_del_encabezado_son_los_de_python():
    texto = ENCABEZADO.read_text(encoding="utf-8")
    d = ModeloDiscreto.desde_continuo(modelos.servo_velocidad(), modelos.PERIODO_MUESTREO_S)

    def arreglo(nombre):
        bloque = re.search(rf"{nombre}\[[^=]*= \{{(.*?)\}};", texto, re.S).group(1)
        return [float(x) for x in re.findall(r"-?\d[\d.e+-]*", bloque.replace("{", " "))]

    ami = arreglo("kAmI")
    for i in range(3):
        for j in range(3):
            assert ami[3 * i + j] + (1.0 if i == j else 0.0) == pytest.approx(
                d.A[i][j], rel=1e-12, abs=1e-18
            )
    assert arreglo("kB") == _aprox(list(d.B))
    assert arreglo("kC") == _aprox(list(d.C))
    # Término en s negativo, como en la p. 37.
    assert modelos.servo_velocidad().num[1] < 0


def test_coeficientes_del_motor_son_los_de_python():
    texto = ENCABEZADO_MOTOR.read_text(encoding="utf-8")
    dm = motor.DiscretoMotor.desde(motor.parametros_ajustados(), modelos.PERIODO_MUESTREO_S)
    ami = _arreglo(texto, "kAmI")
    for i in range(4):
        for j in range(4):
            assert ami[4 * i + j] + (1.0 if i == j else 0.0) == pytest.approx(
                dm.A[i][j], rel=1e-12, abs=1e-18
            )
    assert _arreglo(texto, "kBu") == _aprox(list(dm.Bu))
    assert _arreglo(texto, "kBf") == _aprox(list(dm.Bf))
    assert _arreglo(texto, "kC") == _aprox(list(dm.C))
    assert f"kRetardoMuestras = {dm.retardo_muestras};" in texto
    p = motor.parametros_ajustados()
    assert f"kKa = {p.ka!r};" in texto and f"kImax = {p.imax!r};" in texto
