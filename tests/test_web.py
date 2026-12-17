"""El laboratorio web usa los mismos coeficientes y el mismo algoritmo que Python.

sim.js corre en node sobre web/modelos.json y debe reproducir las corridas de
Python hasta 1e-6, y el Bode del lazo abierto hasta 1e-9.
"""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from labremoto import exportar

RAIZ = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")


@pytest.fixture(scope="session")
def exportado(tmp_path_factory):
    destino = tmp_path_factory.mktemp("web")
    exportar.escribir(destino)
    shutil.copy(RAIZ / "web" / "sim.js", destino / "sim.js")
    return destino


def test_archivos_exportados(exportado):
    modelos = json.loads((exportado / "modelos.json").read_text(encoding="utf-8"))
    js = (exportado / "modelos.js").read_text(encoding="utf-8")
    assert js.startswith("window.MODELOS = ")
    assert json.loads(js.removeprefix("window.MODELOS = ").rstrip().removesuffix(";")) == modelos
    assert set(modelos["plantas"]) == {"servo_velocidad", "servo_posicion", "motor", "filtro"}
    assert modelos["plantas"]["servo_velocidad"]["pid"]["kp"] == 0.03


def test_web_del_repositorio_al_dia(exportado):
    """web/modelos.json del repositorio coincide con lo que exporta el código actual.

    Se compara con tolerancia relativa de 1e-12: scipy en otra plataforma puede
    discretizar con una diferencia en el último bit.
    """
    versionado = json.loads((RAIZ / "web" / "modelos.json").read_text(encoding="utf-8"))
    actual = json.loads((exportado / "modelos.json").read_text(encoding="utf-8"))
    _iguales(versionado, actual)


def _iguales(a, b, ruta="$"):
    if isinstance(a, dict):
        assert isinstance(b, dict) and a.keys() == b.keys(), ruta
        for k in a:
            _iguales(a[k], b[k], f"{ruta}.{k}")
    elif isinstance(a, list):
        assert isinstance(b, list) and len(a) == len(b), ruta
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            _iguales(x, y, f"{ruta}[{i}]")
    elif isinstance(a, float) or isinstance(b, float):
        assert a == pytest.approx(b, rel=1e-12, abs=1e-18), ruta
    else:
        assert a == b, ruta


def test_main_escribe_en_web(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(exportar, "tabla_referencia", lambda: {"corridas": {}})
    exportar.main()
    assert (tmp_path / "web" / "modelos.js").exists()
    assert "modelos.json" in capsys.readouterr().out


@pytest.mark.skipif(NODE is None, reason="node no está instalado")
def test_js_reproduce_python(exportado):
    salida = subprocess.run(
        [NODE, str(RAIZ / "tests" / "js" / "correr.js"), str(exportado)],
        capture_output=True,
        text=True,
        check=True,
    )
    js = json.loads(salida.stdout)
    ref = json.loads((exportado / "referencia.json").read_text(encoding="utf-8"))
    assert set(js["corridas"]) == set(ref["corridas"])
    for clave, r in ref["corridas"].items():
        j = js["corridas"][clave]
        assert j["n"] == r["n"] and j["paso"] == r["paso"], clave
        for campo in ("t", "y", "u"):
            assert np.max(np.abs(np.array(j[campo]) - np.array(r[campo]))) < 1e-6, (clave, campo)
        assert j["suma_y"] == pytest.approx(r["suma_y"], rel=1e-9, abs=1e-9)
        assert j["suma_u"] == pytest.approx(r["suma_u"], rel=1e-9, abs=1e-9)
    for nombre, b in js["bode"].items():
        w = np.array(b["w"])
        p = exportar.bode_referencia(nombre, w)
        assert np.allclose(b["mag_db"], p["mag_db"], atol=1e-9)
        assert np.allclose(b["fase"], p["fase"], atol=1e-9)
