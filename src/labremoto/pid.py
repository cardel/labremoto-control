"""PID discreto en forma paralela con antiwindup por integración condicional.

La tesis parametriza el controlador con Kp, Ki y Kd independientes (p. 62 y
p. 82) y corre los bloques de Scicos con periodo de 30 us (p. 54). La forma
ideal de la p. 18, ec. (5), equivale con Kp = K, Ki = K/Ti y Kd = K Td.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import control as ct

from . import modelos


@dataclass
class PIDDiscreto:
    """u[k] = Kp e[k] + I[k] + D[k].

    - Integral por Euler hacia atrás: I[k] = I[k-1] + Ki Ts e[k].
    - Derivada sobre el error con filtro de primer orden de constante ``tf``:
      D[k] = (tf D[k-1] + Kd (e[k] - e[k-1])) / (tf + Ts); con tf = 0 es la
      diferencia hacia atrás pura. En la primera muestra e[k-1] = e[k].
    - Antiwindup: si u se sale de [u_min, u_max] y el error empuja hacia
      afuera, la integral no se actualiza en esa muestra.
    """

    kp: float
    ki: float
    kd: float = 0.0
    ts: float = modelos.PERIODO_MUESTREO_S
    u_min: float = modelos.RANGO_DAQ_V[0]
    u_max: float = modelos.RANGO_DAQ_V[1]
    tf: float = 0.0
    _i: float = field(default=0.0, init=False, repr=False)
    _d: float = field(default=0.0, init=False, repr=False)
    _e_ant: float | None = field(default=None, init=False, repr=False)

    def reiniciar(self) -> None:
        """Borra la memoria del controlador."""
        self._i = 0.0
        self._d = 0.0
        self._e_ant = None

    def paso(self, r: float, y: float) -> float:
        """Calcula la acción para la referencia ``r`` y la medición ``y``."""
        e = r - y
        e_ant = e if self._e_ant is None else self._e_ant
        d = (self.tf * self._d + self.kd * (e - e_ant)) / (self.tf + self.ts)
        i = self._i + self.ki * self.ts * e
        u = self.kp * e + i + d
        if u > self.u_max:
            u = self.u_max
            if e > 0:
                i = self._i
        elif u < self.u_min:
            u = self.u_min
            if e < 0:
                i = self._i
        self._i = i
        self._d = d
        self._e_ant = e
        return u

    def tf_continua(self) -> ct.TransferFunction:
        """Equivalente continuo Kp + Ki/s + Kd s/(tf s + 1), para el Bode."""
        num = [self.kd + self.kp * self.tf, self.kp + self.ki * self.tf, self.ki]
        return ct.tf(num, [self.tf, 1.0, 0.0])
