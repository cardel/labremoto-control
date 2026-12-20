"""Los textos que lee una persona no llevan raya, comillas angulares ni palabras vetadas."""

from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
VETADAS = ("\u2014", "\u00ab", "\u00bb", "prosa", "canónic", "obligatori")
RUTAS = [
    "README.md",
    "firmware/README.md",
    "web/index.html",
    "web/js/servo.js",
    "web/js/filtro.js",
    "web/js/micro.js",
    "web/js/avr_lazo.js",
    "web/js/graficas.js",
    "web/js/remoto.js",
    "web/js/ingreso.js",
    "web/js/practicas.js",
    "web/js/comparar.js",
    "web/remoto.config.js",
    "scripts/banco_virtual.py",
    "src/labremoto/remoto.py",
    "src/labremoto/identidad.py",
    "docs/remoto-emqx.md",
    "docs/referencias.md",
]


@pytest.mark.parametrize("ruta", RUTAS)
def test_sin_marcas_vetadas(ruta):
    texto = (RAIZ / ruta).read_text(encoding="utf-8").lower()
    for marca in VETADAS:
        assert marca not in texto, marca
