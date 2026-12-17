"""Modelos continuos de las plantas del laboratorio, con la página de la tesis.

Las páginas son las impresas al pie del documento de 2010.
"""

from __future__ import annotations

import math
import warnings
from dataclasses import dataclass

import control as ct
import numpy as np

# Ecuación (7), p. 37. El signo del término en s del numerador no sale en el
# texto extraído; la imagen de la página muestra un menos.
SERVO_NUM: tuple[float, ...] = (6.027e-15, -68.42, 916.1)
SERVO_DEN: tuple[float, ...] = (1.0, 6.187, 50.33, 188.9)

# Ecuación (10), p. 42, tal como está impresa.
FILTRO_EC10_NUM: tuple[float, ...] = (4.082e-33,)
FILTRO_EC10_DEN: tuple[float, ...] = (1.400e-48, 4.567e-44, 5.230e-40, 2.470e-36, 4.082e-33)

# Figura 32, p. 41: dos etapas Sallen-Key de ganancia unitaria.
COMPONENTES_FILTRO = {
    "R11": 5.49e3,
    "R12": 7.5e3,
    "C11": 0.033e-6,
    "C12": 0.0047e-6,
    "R21": 13.7e3,
    "R22": 17.8e3,
    "C21": 0.0056e-6,
    "C22": 0.0047e-6,
}

ZONA_MUERTA_V = 0.1
"""Umbral de la zona muerta del servo, p. 35: entre -0.1 V y 0.1 V el motor no arranca."""

RANGO_LINEAL_V = (0.1, 1.7)
"""Rango de operación lineal del servo, p. 36."""

SATURACION_ENTRADA_V = (-1.9, 1.8)
"""Entradas a partir de las cuales la frecuencia deja de crecer en la tabla 4 (p. 35)."""

RANGO_DAQ_V = (-10.0, 10.0)
"""Rango de las salidas analógicas de la tarjeta, p. 72 y tabla de la p. 94."""

VOLTIOS_POR_HZ = 1.0 / 500.0
"""Escala del codificador, p. 63: cuentas en 10 ms (refresco de 100 Hz) divididas entre 5."""

PERIODO_MUESTREO_S = 30e-6
"""Periodo de los bloques de Scicos en RTAI, p. 54 (tsamp = 0.00003)."""


@dataclass(frozen=True)
class ModeloContinuo:
    """Función de transferencia con nombre y la página de donde sale."""

    nombre: str
    num: tuple[float, ...]
    den: tuple[float, ...]
    pagina: str

    def tf(self) -> ct.TransferFunction:
        """Devuelve la función de transferencia de python-control."""
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return ct.tf(list(self.num), list(self.den))

    def respuesta(self, w: np.ndarray | float) -> np.ndarray:
        """Evalúa G(jw) por cociente de polinomios, sin pasar por espacio de estados."""
        s = 1j * np.asarray(w, dtype=float)
        return np.polyval(self.num, s) / np.polyval(self.den, s)

    def ganancia_dc(self) -> float:
        """Ganancia en estado estable, num(0)/den(0)."""
        return self.num[-1] / self.den[-1]


def servo_velocidad() -> ModeloContinuo:
    """Velocidad del servo frente al voltaje de entrada, ecuación (7), p. 37.

    Identificado con IDENT de MATLAB a partir de un escalón de 1 V con retardo de
    1 s durante 5 s (p. 36). Salida en voltios de la escala de velocidad (p. 63).
    El cero en s = +13.39 rad/s hace la planta de fase no mínima.
    """
    return ModeloContinuo("servo_velocidad", SERVO_NUM, SERVO_DEN, "p. 37, ec. (7)")


def servo_posicion() -> ModeloContinuo:
    """Posición del servo: la velocidad de (7) seguida de un integrador por software.

    La tesis obtiene la posición integrando la lectura de velocidad (p. 34 y p. 68).
    """
    return ModeloContinuo("servo_posicion", SERVO_NUM, (*SERVO_DEN, 0.0), "p. 37 y p. 68")


def filtro_ec10() -> ModeloContinuo:
    """Filtro analógico según la ecuación (10), p. 42, tal como está impresa.

    Sus cuatro polos son reales (644, 874, 1609 y 2065 Hz) y su magnitud cae a
    0.64 en 500 Hz, lejos de la tabla 7 (p. 43); ver ``filtro_componentes``.
    """
    return ModeloContinuo("filtro_ec10", FILTRO_EC10_NUM, FILTRO_EC10_DEN, "p. 42, ec. (10)")


def etapa_sallen_key(r1: float, r2: float, c1: float, c2: float) -> tuple[float, float, float]:
    """Coeficientes (a2, a1, a0) del denominador de una etapa Sallen-Key de ganancia unitaria.

    H(s) = 1 / (R1 R2 C1 C2 s^2 + C2 (R1 + R2) s + 1), con C1 en la realimentación y
    C2 a tierra, como en la figura 32 (p. 41).
    """
    return (r1 * r2 * c1 * c2, c2 * (r1 + r2), 1.0)


def filtro_componentes(componentes: dict[str, float] | None = None) -> ModeloContinuo:
    """Filtro Butterworth de cuarto orden armado con los componentes de la figura 32, p. 41.

    Cada etapa da f0 cercana a 1.99 kHz con Q de 1.31 y 0.54, los valores de un
    Butterworth de cuarto orden en 2 kHz, que es el diseño que declara la p. 41.
    """
    c = COMPONENTES_FILTRO if componentes is None else componentes
    e1 = etapa_sallen_key(c["R11"], c["R12"], c["C11"], c["C12"])
    e2 = etapa_sallen_key(c["R21"], c["R22"], c["C21"], c["C22"])
    den = np.polymul(e1, e2)
    den = den / den[0]
    num = (float(den[-1]),)
    return ModeloContinuo("filtro", num, tuple(float(x) for x in den), "p. 41, fig. 32")


def frecuencia_y_q(a2: float, a1: float) -> tuple[float, float]:
    """Frecuencia natural (Hz) y factor de calidad de a2 s^2 + a1 s + 1."""
    w0 = 1.0 / math.sqrt(a2)
    return w0 / (2 * math.pi), math.sqrt(a2) / a1


def zona_muerta(u: float, umbral: float = ZONA_MUERTA_V) -> float:
    """Zona muerta del servo, p. 35: |u| < 0.1 V no mueve el motor.

    Fuera de la zona la tabla 4 no muestra desplazamiento (0.1 V da 250 Hz, la
    misma pendiente que el resto), así que la entrada pasa sin restarle el umbral.
    """
    return 0.0 if abs(u) < umbral else u


def saturacion_servo(u: float, limites: tuple[float, float] = SATURACION_ENTRADA_V) -> float:
    """Recorta la entrada donde la tabla 4 (p. 35) deja de crecer: 1.8 V y -1.9 V."""
    return min(max(u, limites[0]), limites[1])


def no_linealidad_servo(u: float) -> float:
    """Zona muerta seguida de saturación, la estática de entrada del servo."""
    return saturacion_servo(zona_muerta(u))


def velocidad_maxima_disturbio(x: float, signo: float = 1.0) -> float:
    """Máxima salida del servo con el freno en ``x``, ecuaciones (8) y (9), p. 40.

    Vmax(x) = a * 7.09 * x^(-1.13), con a = 1 si Vin >= 0 y a = -1 si Vin < 0.
    El freno va de 1 a 10; con x = 0 no hay freno y se devuelve infinito.
    """
    if x < 0 or x > 10:
        raise ValueError("el freno va de 0 a 10")
    a = 1.0 if signo >= 0 else -1.0
    if x == 0:
        return a * math.inf
    return a * 7.09 * x ** (-1.13)


def frecuencia_a_voltaje(f_hz: float) -> float:
    """Convierte la frecuencia del codificador en voltaje de velocidad, p. 63."""
    return f_hz * VOLTIOS_POR_HZ


def velocidad_medida(v: float, refresco_hz: float = 100.0) -> float:
    """Velocidad que entrega el contador de flancos, p. 63.

    Cuenta flancos del canal A durante 1/refresco segundos y divide entre 5, así
    que la lectura avanza a saltos de 0.2 V con refresco de 100 Hz.
    """
    cuentas = math.floor(abs(v) / VOLTIOS_POR_HZ / refresco_hz)
    return math.copysign(cuentas * refresco_hz * VOLTIOS_POR_HZ, v) if cuentas else 0.0
