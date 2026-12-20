"""La pestaña Filtro arma el circuito de CircuitJS con los componentes de Python."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from labremoto import modelos

RAIZ = Path(__file__).resolve().parents[1]
FILTRO = (RAIZ / "web" / "js" / "filtro.js").read_text(encoding="utf-8")


def test_componentes_de_la_figura_32():
    bloque = re.search(r"var COMPONENTES = \{(.*?)\};", FILTRO, re.S).group(1)
    js = {k: float(v) for k, v in re.findall(r"(\w+): ([\d.e-]+)", bloque)}
    assert js.keys() == modelos.COMPONENTES_FILTRO.keys()
    for k, v in modelos.COMPONENTES_FILTRO.items():
        assert js[k] == pytest.approx(v, rel=1e-12), k


def test_circuito_usa_cada_componente():
    # Cada resistencia y condensador del circuito toma su valor de COMPONENTES.
    for k in modelos.COMPONENTES_FILTRO:
        assert f"c.{k}" in FILTRO, k


def test_pagina_carga_todo_desde_el_repositorio():
    html = (RAIZ / "web" / "index.html").read_text(encoding="utf-8")
    for src in re.findall(r'<script src="([^"]+)"', html):
        assert not src.startswith("http"), src
        assert (RAIZ / "web" / src).exists(), src


@pytest.mark.skipif(shutil.which("node") is None, reason="falta node")
@pytest.mark.parametrize("archivo", ["practicas.test.js", "ecuaciones.test.js", "comparar.test.js"])
def test_guiones_de_la_pagina(archivo):
    ruta = Path(__file__).resolve().parent / "js" / archivo
    r = subprocess.run(["node", "--test", str(ruta)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-3000:]
