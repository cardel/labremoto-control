"""Corridas en lazo abierto y en lazo cerrado, y métricas de la respuesta."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .pid import PIDDiscreto
from .planta import Planta


@dataclass(frozen=True)
class Corrida:
    """Señales muestreadas de una corrida."""

    t: np.ndarray
    r: np.ndarray
    u: np.ndarray
    y: np.ndarray


def lazo_abierto(
    planta: Planta, amplitud: float, duracion: float, t_escalon: float = 0.0
) -> Corrida:
    """Escalón de ``amplitud`` aplicado en ``t_escalon`` directamente a la planta."""
    planta.reiniciar()
    ts = planta.periodo
    n = round(duracion / ts) + 1
    t = np.arange(n) * ts
    u = np.where(t >= t_escalon - ts / 2, amplitud, 0.0)
    y = np.empty(n)
    for k in range(n):
        y[k] = planta.leer()
        planta.aplicar(float(u[k]))
        planta.avanzar(ts)
    return Corrida(t, u.copy(), u, y)


def lazo_cerrado(
    planta: Planta,
    pid: PIDDiscreto,
    referencia: float,
    duracion: float,
    t_escalon: float = 0.0,
    disturbio: tuple[float, float] | None = None,
) -> Corrida:
    """Escalón de referencia con el PID en el lazo.

    ``disturbio`` es (instante, valor del freno): desde ese instante la planta
    lo mantiene. En cada muestra se lee y, se calcula u y se avanza un periodo.
    """
    planta.reiniciar()
    pid.reiniciar()
    ts = planta.periodo
    n = round(duracion / ts) + 1
    t = np.arange(n) * ts
    r = np.where(t >= t_escalon - ts / 2, referencia, 0.0)
    y = np.empty(n)
    u = np.empty(n)
    k_dist = n if disturbio is None else round(disturbio[0] / ts)
    for k in range(n):
        if k == k_dist:
            planta.disturbio = disturbio[1]
        y[k] = planta.leer()
        u[k] = pid.paso(float(r[k]), float(y[k]))
        planta.aplicar(float(u[k]))
        planta.avanzar(ts)
    return Corrida(t, r, u, y)


@dataclass(frozen=True)
class Metricas:
    """Sobrepaso (%), tiempo de pico, tiempo de establecimiento (s) y error final."""

    sobrepaso: float
    pico: float
    tiempo_pico: float
    establecimiento: float
    error_final: float


def metricas_escalon(
    t: np.ndarray, y: np.ndarray, final: float, t_escalon: float = 0.0, banda: float = 0.02
) -> Metricas:
    """Métricas de un escalón respecto de ``final``; el establecimiento usa la banda dada.

    El error final es ``final`` menos el promedio del último 5 % de la corrida.
    """
    k_pico = int(np.argmax(y))
    pico = float(y[k_pico])
    sobrepaso = max(0.0, (pico - final) / abs(final) * 100.0)
    fuera = np.nonzero(np.abs(y - final) > banda * abs(final))[0]
    if len(fuera) == 0:
        est = 0.0
    elif fuera[-1] == len(y) - 1:
        est = float("inf")
    else:
        est = float(t[fuera[-1] + 1] - t_escalon)
    cola = y[int(len(y) * 0.95) :]
    return Metricas(
        sobrepaso=sobrepaso,
        pico=pico,
        tiempo_pico=float(t[k_pico] - t_escalon),
        establecimiento=est,
        error_final=float(final - np.mean(cola)),
    )
