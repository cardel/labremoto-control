"""Los textos que lee una persona no llevan raya, comillas angulares ni palabras vetadas."""

from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
VETADAS = ("\u2014", "\u00ab", "\u00bb", "prosa", "canónic", "obligatori")


@pytest.mark.parametrize("ruta", ["README.md", "web/index.html"])
def test_sin_marcas_vetadas(ruta):
    texto = (RAIZ / ruta).read_text(encoding="utf-8").lower()
    for marca in VETADAS:
        assert marca not in texto, marca
