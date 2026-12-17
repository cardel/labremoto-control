"""Plantas: interfaz común y versión simulada de paso fijo.

``Planta`` es lo que ve el controlador: se le aplica una entrada, se deja correr
un intervalo y se lee la salida. ``PlantaSimulada`` discretiza un modelo
continuo; una ``PlantaSerie`` futura hablaría con un microcontrolador por el
puerto serie con la misma interfaz.
"""

from __future__ import annotations

import math
import warnings
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import scipy.linalg as la
import scipy.signal as sig

from . import modelos

Matriz = tuple[tuple[float, ...], ...]


@dataclass(frozen=True)
class ModeloDiscreto:
    """Realización discreta x[k+1] = A x[k] + B u[k], y[k] = C x[k] + D u[k]."""

    nombre: str
    A: Matriz
    B: tuple[float, ...]
    C: tuple[float, ...]
    D: float
    ts: float

    @classmethod
    def desde_continuo(cls, modelo: modelos.ModeloContinuo, ts: float) -> ModeloDiscreto:
        """Discretiza con retenedor de orden cero; la realización se equilibra antes."""
        den = np.asarray(modelo.den, dtype=float)
        num = np.asarray(modelo.num, dtype=float) / den[0]
        den = den / den[0]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            A, B, C, D = sig.tf2ss(num, den)
        A, T = la.matrix_balance(A, permute=False)
        B = np.linalg.solve(T, B)
        C = C @ T
        Ad, Bd, Cd, Dd, _ = sig.cont2discrete((A, B, C, D), ts, method="zoh")
        return cls(
            nombre=modelo.nombre,
            A=tuple(tuple(float(v) for v in fila) for fila in Ad),
            B=tuple(float(v) for v in Bd[:, 0]),
            C=tuple(float(v) for v in Cd[0, :]),
            D=float(Dd[0, 0]),
            ts=ts,
        )

    @property
    def orden(self) -> int:
        """Número de estados."""
        return len(self.B)

    def ganancia_dc(self) -> float:
        """C (I - A)^-1 B + D."""
        A = np.array(self.A)
        x = np.linalg.solve(np.eye(self.orden) - A, np.array(self.B))
        return float(np.dot(self.C, x) + self.D)

    def como_dict(self) -> dict:
        """Coeficientes listos para JSON."""
        return {
            "A": [list(f) for f in self.A],
            "B": list(self.B),
            "C": list(self.C),
            "D": self.D,
            "ts": self.ts,
        }


def numero_de_pasos(dt: float, periodo: float) -> int:
    """Cuántos periodos caben en ``dt``; falla si no es un múltiplo entero."""
    n = round(dt / periodo)
    if n < 1 or abs(n * periodo - dt) > 1e-9 * max(dt, periodo):
        raise ValueError("dt tiene que ser un múltiplo entero del periodo")
    return n


class Planta(ABC):
    """Interfaz de una planta muestreada: aplicar entrada, avanzar, leer salida."""

    periodo: float

    @abstractmethod
    def aplicar(self, u: float) -> None:
        """Fija la entrada que se mantiene hasta la próxima llamada."""

    @abstractmethod
    def avanzar(self, dt: float) -> None:
        """Deja correr la planta ``dt`` segundos con la entrada fija."""

    @abstractmethod
    def leer(self) -> float:
        """Salida en el instante actual."""

    @abstractmethod
    def reiniciar(self) -> None:
        """Vuelve al reposo."""


class PlantaSimulada(Planta):
    """Modelo discreto de paso fijo con las no linealidades medidas en la tesis.

    - ``entrada``: estática aplicada a la entrada (zona muerta y saturación del servo).
    - ``integrar``: añade el integrador por software de la posición (p. 68),
      p[k+1] = p[k] + Ts v[k].
    - ``limite_salida``: recorte de la salida, por ejemplo el rango de la tarjeta.
    - ``disturbio``: valor del freno de 0 a 10; limita la velocidad con (8), p. 40.
    """

    def __init__(
        self,
        modelo: ModeloDiscreto,
        entrada: Callable[[float], float] | None = None,
        integrar: bool = False,
        limite_salida: tuple[float, float] | None = None,
        admite_disturbio: bool = False,
    ) -> None:
        self.modelo = modelo
        self.periodo = modelo.ts
        self._entrada = entrada
        self._integrar = integrar
        self._limite = limite_salida
        self._admite_disturbio = admite_disturbio
        self.reiniciar()

    def reiniciar(self) -> None:
        self._x = [0.0] * self.modelo.orden
        self._u = 0.0
        self._p = 0.0
        self._lim_v = math.inf
        self.disturbio = 0.0

    @property
    def disturbio(self) -> float:
        """Valor actual del freno."""
        return self._disturbio

    @disturbio.setter
    def disturbio(self, x: float) -> None:
        if x and not self._admite_disturbio:
            raise ValueError(f"la planta {self.modelo.nombre} no tiene freno")
        self._lim_v = abs(modelos.velocidad_maxima_disturbio(x))
        self._disturbio = x

    def aplicar(self, u: float) -> None:
        self._u = self._entrada(u) if self._entrada else u

    def _velocidad(self) -> float:
        m = self.modelo
        v = m.D * self._u
        for c, x in zip(m.C, self._x, strict=True):
            v += c * x
        return min(max(v, -self._lim_v), self._lim_v)

    def leer(self) -> float:
        y = self._p if self._integrar else self._velocidad()
        if self._limite:
            y = min(max(y, self._limite[0]), self._limite[1])
        return y

    def paso(self) -> None:
        """Avanza un periodo de muestreo."""
        m = self.modelo
        if self._integrar:
            self._p += m.ts * self._velocidad()
        x = self._x
        u = self._u
        nuevo = []
        for fila, b in zip(m.A, m.B, strict=True):
            acc = b * u
            for a, xi in zip(fila, x, strict=True):
                acc += a * xi
            nuevo.append(acc)
        self._x = nuevo

    def avanzar(self, dt: float) -> None:
        for _ in range(numero_de_pasos(dt, self.periodo)):
            self.paso()


PLANTAS = ("servo_velocidad", "servo_posicion", "filtro", "motor")


def crear_planta(nombre: str, ts: float = modelos.PERIODO_MUESTREO_S) -> Planta:
    """Construye una de las plantas del laboratorio con su periodo de muestreo.

    ``motor`` es el modelo físico de ``labremoto.motor``, ajustado a la ec. (7).
    """
    if nombre == "servo_velocidad":
        d = ModeloDiscreto.desde_continuo(modelos.servo_velocidad(), ts)
        return PlantaSimulada(d, entrada=modelos.no_linealidad_servo, admite_disturbio=True)
    if nombre == "servo_posicion":
        d = ModeloDiscreto.desde_continuo(modelos.servo_velocidad(), ts)
        d = ModeloDiscreto("servo_posicion", d.A, d.B, d.C, d.D, d.ts)
        return PlantaSimulada(
            d, entrada=modelos.no_linealidad_servo, integrar=True, admite_disturbio=True
        )
    if nombre == "motor":
        from .motor import PlantaMotor

        return PlantaMotor(ts=ts)
    if nombre == "filtro":
        d = ModeloDiscreto.desde_continuo(modelos.filtro_componentes(), ts)
        return PlantaSimulada(d, limite_salida=modelos.RANGO_DAQ_V)
    raise ValueError(f"planta desconocida: {nombre}")
