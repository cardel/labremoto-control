"""El firmware usa los coeficientes discretos que exporta Python.

La cadena es src/labremoto -> web/modelos.json (test_web.py comprueba que el
archivo está al día) -> firmware/lib/labcore/src/modelo_servo_generado.h.
Si alguien cambia el modelo y no regenera el encabezado, esta prueba falla.
"""

import importlib.util
import json
import re
from pathlib import Path

from labremoto import modelos
from labremoto.planta import ModeloDiscreto

RAIZ = Path(__file__).resolve().parents[1]
GUION = RAIZ / "scripts" / "generar_modelo_firmware.py"
ENCABEZADO = RAIZ / "firmware" / "lib" / "labcore" / "src" / "modelo_servo_generado.h"


def _generador():
    spec = importlib.util.spec_from_file_location("generar_modelo_firmware", GUION)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_encabezado_al_dia():
    gen = _generador()
    esperado = gen.generar(json.loads((RAIZ / "web" / "modelos.json").read_text(encoding="utf-8")))
    assert ENCABEZADO.read_text(encoding="utf-8") == esperado


def test_comprobar_detecta_desincronizacion(tmp_path, monkeypatch, capsys):
    gen = _generador()
    falso = tmp_path / "modelo.h"
    falso.write_text("// otro modelo\n", encoding="utf-8")
    monkeypatch.setattr(gen, "DESTINO", falso)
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
            assert ami[3 * i + j] + (1.0 if i == j else 0.0) == d.A[i][j]
    assert arreglo("kB") == list(d.B)
    assert arreglo("kC") == list(d.C)
    # Término en s negativo, como en la p. 37.
    assert modelos.servo_velocidad().num[1] < 0
