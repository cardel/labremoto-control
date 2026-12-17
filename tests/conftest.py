"""Corridas costosas compartidas por varias pruebas (periodo de 30 us de la tesis)."""

import pytest

from labremoto import PIDDiscreto, crear_planta, lazo_abierto, lazo_cerrado
from labremoto.datos_tesis import PID_VELOCIDAD_TESIS


@pytest.fixture(scope="session")
def escalon_servo():
    """Escalón de 1 V al servo en lazo abierto, 5 s como en la p. 36."""
    return lazo_abierto(crear_planta("servo_velocidad"), 1.0, 5.0)


@pytest.fixture(scope="session")
def pi_tesis_no_lineal():
    """PI de la p. 82 sobre el servo con zona muerta y saturación."""
    return lazo_cerrado(
        crear_planta("servo_velocidad"), PIDDiscreto(**PID_VELOCIDAD_TESIS), 1.0, 10.0
    )


@pytest.fixture(scope="session")
def pi_tesis_lineal():
    """PI de la p. 82 sobre el modelo (7) sin las no linealidades de entrada."""
    planta = crear_planta("servo_velocidad")
    planta._entrada = None
    return lazo_cerrado(planta, PIDDiscreto(**PID_VELOCIDAD_TESIS), 1.0, 10.0)


def pytest_terminal_summary(terminalreporter):
    """Avisa cuando hay pruebas saltadas: casi siempre falta node o el firmware compilado."""
    saltadas = terminalreporter.stats.get("skipped", [])
    if saltadas:
        terminalreporter.write_line(
            f"AVISO: pruebas saltadas, {len(saltadas)} (falta node o el firmware compilado con "
            "PlatformIO). `make pruebas` compila el firmware y las corre todas.",
            yellow=True,
            bold=True,
        )
