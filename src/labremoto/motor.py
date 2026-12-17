"""Motor DC con freno de corrientes parásitas, carga resonante y codificador incremental.

Modelo físico del servosistema ES151 de la tesis (sección 3.2.1), ajustado para
que reproduzca el escalón de la ecuación (7), p. 37. Estados, con la carga del
lado de salida del reductor:

- ``i``: corriente de armadura [A];
- ``wm``: velocidad del eje del motor [rad/s];
- ``d``: torsión del resorte de la carga, ``thm / n - thl`` [rad];
- ``wl``: velocidad del eje de salida, después del resorte [rad/s].

Ecuaciones::

    L di/dt  = Ka u - R i - Ke wm
    Jm dwm/dt = Kt i - bm wm - (k d + cs (wm / n - wl)) / n + Tf
    dd/dt    = wm / n - wl
    Jl dwl/dt = k d + cs (wm / n - wl) - bl wl

``Tf = -cf(x) wm`` es el par del freno. La p. 39 dice que sale de corrientes
parásitas y que se opone al par del motor; que sea proporcional a la velocidad
es un supuesto de este modelo, el de un freno de corrientes parásitas a baja
velocidad. El codificador va en el eje de salida, con la escala de la p. 63: el
canal A da 500 Hz por voltio con 1024 pulsos por vuelta.

Las ecuaciones son las del control por armadura. La tesis selecciona el control
por campo (p. 31 y 32). Con la inductancia de armadura pequeña, el modelo de
control por campo de Kuo (corriente de armadura constante, par proporcional a
la corriente de campo y rozamiento viscoso ``bm``) tiene la misma función de
transferencia con ``bm = Kt Ke / R``: ``matrices_campo()`` lo arma y
``tests/test_motor.py`` comprueba que el ajuste a la ec. (7) es el mismo. Lo que
no es equivalente es el canal de corriente y el límite de 2 A, que aquí son
variables de un accionamiento por armadura equivalente y no medidas del ES151.

Las páginas son las impresas al pie del documento de 2010.
"""

from __future__ import annotations

import math
import warnings
from dataclasses import asdict, dataclass, replace

import numpy as np
import scipy.linalg as la
import scipy.signal as sig
from scipy.optimize import least_squares

from . import modelos
from .planta import Planta, numero_de_pasos

RELACION_REDUCTOR = 30.0
"""Relación motor a eje de salida, p. 32 (tablas 2 y 3 dan 33.5 y la tesis adopta la de fábrica)."""

PULSOS_REFERENCIA = 1024
"""Pulsos por vuelta, por el nombre del CB-1024L (p. 33); la tabla 16 solo dice resolución alta.
Con 1024 vale V = f/500 (p. 63)."""

CORRIENTE_MAXIMA_A = 2.0
"""Máxima corriente de armadura, tabla 15 (p. 94); la p. 39 la mide con el freno a tope."""

TENSION_NOMINAL_V = 24.0
"""Voltaje de operación del motor, tabla 15."""

VELOCIDAD_MAXIMA_RPM = 6000.0
"""Máxima velocidad del motor con control de campo, p. 31, y tabla 15."""

CONSTANTE_MOTOR = TENSION_NOMINAL_V / (VELOCIDAD_MAXIMA_RPM * 2 * math.pi / 60)
"""Kt = Ke en unidades SI [N m/A = V s/rad], de 24 V a 6000 rpm. Supuesto: la tabla 15
da 0.0033 con unidades N/m, once veces menos, y con ese valor el motor giraría a
69 000 rpm en vacío."""

RESISTENCIA_OHM = TENSION_NOMINAL_V / 3.0
"""Supuesto: 24 V entre los 3 A de máxima corriente de operación de la tabla 15."""

INDUCTANCIA_H = 1e-3 * RESISTENCIA_OHM
"""Supuesto: constante de tiempo eléctrica de 1 ms; el escalón no la distingue."""

ESCALA_V_POR_RAD_S = PULSOS_REFERENCIA / (2 * math.pi * 500.0)
"""Voltios de la escala de la tesis por rad/s del eje de salida: f = N w / 2 pi y V = f / 500."""


@dataclass(frozen=True)
class ParametrosMotor:
    """Parámetros físicos en unidades SI; ``ka`` es la ganancia del módulo de potencia [V/V]."""

    r: float
    l: float  # noqa: E741
    kt: float
    ke: float
    ka: float
    jm: float
    bm: float
    k: float
    cs: float
    jl: float
    bl: float
    n: float
    imax: float
    retardo: float

    def como_dict(self) -> dict:
        """Parámetros listos para JSON."""
        return asdict(self)


# Resultado de ``ajustar()`` con los valores de arriba; tests/test_motor.py comprueba
# que el ajuste los reproduce.
AJUSTE = {
    "ka": 17.03097,
    "jm": 2.748782e-05,
    "k": 0.4860739,
    "jl": 0.01515804,
    "retardo": 0.08585281,
}


CERO_EC7_RAD_S = 916.1 / 68.42
"""Cero de la ec. (7) en el semiplano derecho, s = +13.39 rad/s."""

# Resultado de ``ajustar(con_retardo=False, cero=True)``: el factor (1 - s/13.39) de la
# ec. (7) en cascada con el motor, sin retardo. tests/test_motor.py lo comprueba.
AJUSTE_CERO = {
    "ka": 17.04819,
    "jm": 2.952165e-05,
    "k": 0.5246915,
    "jl": 0.01715567,
    "retardo": 0.0,
}


def parametros_ajustados(**cambios: float) -> ParametrosMotor:
    """Parámetros del ajuste a la ec. (7); ``cambios`` reemplaza los que se pidan."""
    p = ParametrosMotor(
        r=RESISTENCIA_OHM,
        l=INDUCTANCIA_H,
        kt=CONSTANTE_MOTOR,
        ke=CONSTANTE_MOTOR,
        bm=0.0,
        cs=0.0,
        bl=0.0,
        n=RELACION_REDUCTOR,
        imax=CORRIENTE_MAXIMA_A,
        **AJUSTE,
    )
    return replace(p, **cambios)


def matrices(p: ParametrosMotor) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Matrices continuas A, B de la entrada, B del par del freno y C de la velocidad en V."""
    n = p.n
    A = np.array(
        [
            [-p.r / p.l, -p.ke / p.l, 0.0, 0.0],
            [p.kt / p.jm, -(p.bm + p.cs / n**2) / p.jm, -p.k / (n * p.jm), p.cs / (n * p.jm)],
            [0.0, 1.0 / n, 0.0, -1.0],
            [0.0, p.cs / (n * p.jl), p.k / p.jl, -(p.cs + p.bl) / p.jl],
        ]
    )
    bu = np.array([p.ka / p.l, 0.0, 0.0, 0.0])
    bf = np.array([0.0, 1.0 / p.jm, 0.0, 0.0])
    c = np.array([0.0, 0.0, 0.0, ESCALA_V_POR_RAD_S])
    return A, bu, bf, c


def matrices_campo(p: ParametrosMotor) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Matrices del control por campo (Kuo), el modo que la tesis selecciona en las p. 31 y 32.

    El primer estado es la corriente de campo: ``L di/dt = Ka u - R i``. La armadura va a
    corriente constante, así que el par es ``Kt i`` y no hay fuerza contraelectromotriz en
    el circuito; el amortiguamiento que en el control por armadura pone ``Kt Ke / R`` lo
    pone aquí un rozamiento viscoso ``bm`` de ese mismo valor. Solo sirve para comprobar
    que las dos formas dan el mismo ajuste a la ec. (7).
    """
    A, bu, bf, c = matrices(replace(p, ke=0.0, bm=p.bm + p.kt * p.ke / p.r))
    return A, bu, bf, c


def _salida_con_cero(A: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Fila de salida de (1 - s/13.39) por el motor: c - c A / z, porque c B = 0."""
    return c - c @ A / CERO_EC7_RAD_S


def funcion_transferencia(
    p: ParametrosMotor | None = None, cero: bool = False
) -> modelos.ModeloContinuo:
    """Velocidad en V frente a la entrada en V, sin freno, sin retardo y sin no linealidades.

    Con ``cero`` multiplica por el factor (1 - s/13.39) de la ec. (7); entonces conviene
    pasar los parámetros de ``AJUSTE_CERO``.
    """
    p = parametros_ajustados() if p is None else p
    A, bu, _, c = matrices(p)
    if cero:
        c = _salida_con_cero(A, c)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        num, den = sig.ss2tf(A, bu[:, None], c[None, :], np.zeros((1, 1)))
    num = num[0]
    num = num[np.argmax(np.abs(num) > 1e-9 * np.max(np.abs(num))) :]
    return modelos.ModeloContinuo(
        "motor",
        tuple(float(v) for v in num),
        tuple(float(v) for v in den),
        "ajuste a la ec. (7), p. 37",
    )


def ganancia_dc(p: ParametrosMotor) -> float:
    """Velocidad final en V por voltio de entrada, sin freno: -C A^-1 B."""
    A, bu, _, c = matrices(p)
    return float(-c @ np.linalg.solve(A, bu))


def coeficiente_freno(x: float, p: ParametrosMotor | None = None) -> float:
    """Coeficiente viscoso del freno cf(x) [N m s/rad] en el eje del motor.

    Se calibra para que la máxima velocidad con el freno en ``x`` sea la de la
    ec. (8), p. 40. La p. 39 dice que en esa velocidad la corriente llega a 2 A,
    así que el tope lo pone el límite de corriente del módulo; si con la entrada
    saturada en 1.8 V (tabla 4) el motor no alcanza a pedir esa corriente, el
    tope lo pone la tensión. Se toma el menor de los dos coeficientes.
    """
    p = parametros_ajustados() if p is None else p
    v = abs(modelos.velocidad_maxima_disturbio(x))
    if math.isinf(v):
        return 0.0
    wm = p.n * v / ESCALA_V_POR_RAD_S
    b = p.bm + p.bl / p.n**2
    c_corriente = p.kt * p.imax / wm - b
    u_max = modelos.SATURACION_ENTRADA_V[1]
    c_tension = (p.ka * u_max * p.kt / wm - p.kt * p.ke) / p.r - b
    return max(0.0, min(c_corriente, c_tension))


@dataclass(frozen=True)
class DiscretoMotor:
    """x[k+1] = A x[k] + Bu u[k - nd] + Bf Tf[k], con retención de orden cero."""

    A: tuple[tuple[float, ...], ...]
    Bu: tuple[float, ...]
    Bf: tuple[float, ...]
    C: tuple[float, ...]
    ts: float
    retardo_muestras: int

    @classmethod
    def desde(cls, p: ParametrosMotor, ts: float) -> DiscretoMotor:
        """Discretiza A, Bu y Bf juntas con la exponencial de la matriz aumentada."""
        A, bu, bf, c = matrices(p)
        m = np.zeros((6, 6))
        m[:4, :4] = A
        m[:4, 4] = bu
        m[:4, 5] = bf
        e = la.expm(m * ts)
        return cls(
            A=tuple(tuple(float(v) for v in fila) for fila in e[:4, :4]),
            Bu=tuple(float(v) for v in e[:4, 4]),
            Bf=tuple(float(v) for v in e[:4, 5]),
            C=tuple(float(v) for v in c),
            ts=ts,
            retardo_muestras=round(p.retardo / ts),
        )

    def como_dict(self) -> dict:
        """Coeficientes listos para JSON."""
        return {
            "A": [list(f) for f in self.A],
            "Bu": list(self.Bu),
            "Bf": list(self.Bf),
            "C": list(self.C),
            "ts": self.ts,
            "retardo_muestras": self.retardo_muestras,
        }


class PlantaMotor(Planta):
    """Motor con freno, retardo de entrada, límite de corriente y codificador incremental.

    Cada periodo:

    1. la entrada pasa por la zona muerta y la saturación de la tabla 4 y entra en
       una cola de ``retardo_muestras`` periodos (``retardo=False`` la quita);
    2. antes del paso, la tensión de armadura se recorta a ``Ke wm +- R imax``, la que
       deja la corriente en ``imax``: es el límite de corriente del módulo de potencia;
    3. el estado avanza con esa entrada y el par del freno ``-cf wm``;
    4. el ángulo del eje de salida avanza ``ts wl`` y se reduce a [0, 2 pi).

    ``leer()`` devuelve la velocidad del eje de salida en la escala de la tesis.
    """

    def __init__(
        self,
        parametros: ParametrosMotor | None = None,
        ts: float = modelos.PERIODO_MUESTREO_S,
        pulsos_por_vuelta: int = PULSOS_REFERENCIA,
        retardo: bool = True,
    ) -> None:
        self.parametros = parametros_ajustados() if parametros is None else parametros
        self.modelo = DiscretoMotor.desde(self.parametros, ts)
        self.periodo = ts
        self.pulsos_por_vuelta = pulsos_por_vuelta
        self._nd = self.modelo.retardo_muestras if retardo else 0
        p = self.parametros
        self._u_por_wm = p.ke / p.ka
        self._u_imax = p.r * p.imax / p.ka
        self.reiniciar()

    def reiniciar(self) -> None:
        self._x = [0.0, 0.0, 0.0, 0.0]
        self._cola = [0.0] * self._nd
        self._k = 0
        self._u = 0.0
        self._angulo = 0.0
        self.disturbio = 0.0

    @property
    def disturbio(self) -> float:
        """Valor del freno, de 0 a 10."""
        return self._disturbio

    @disturbio.setter
    def disturbio(self, x: float) -> None:
        self._cf = coeficiente_freno(x, self.parametros)
        self._disturbio = x

    @property
    def coeficiente_freno(self) -> float:
        """cf del freno puesto [N m s/rad]."""
        return self._cf

    @property
    def corriente(self) -> float:
        """Corriente de armadura [A]."""
        return self._x[0]

    @property
    def angulo(self) -> float:
        """Ángulo del eje de salida en [0, 2 pi)."""
        return self._angulo

    def canales(self) -> tuple[int, int]:
        """Niveles de A y B; B va un cuarto de ciclo atrás de A con giro positivo."""
        f = self._angulo * self.pulsos_por_vuelta / (2 * math.pi)
        f -= math.floor(f)
        g = f - 0.25
        if g < 0:
            g += 1
        return (1 if f < 0.5 else 0, 1 if g < 0.5 else 0)

    def aplicar(self, u: float) -> None:
        self._u = modelos.no_linealidad_servo(u)

    # Límite de corriente del módulo: la tensión de armadura Ka u se recorta a
    # Ke wm +- R imax, la que sostiene la corriente en imax a esa velocidad.
    # Las dos constantes se calculan una vez, como en el firmware.
    def _umax_i(self, wm: float) -> float:
        return self._u_por_wm * wm + self._u_imax

    def _umin_i(self, wm: float) -> float:
        return self._u_por_wm * wm - self._u_imax

    def leer(self) -> float:
        y = 0.0
        for c, x in zip(self.modelo.C, self._x, strict=True):
            y += c * x
        return y

    def paso(self) -> None:
        """Avanza un periodo de muestreo."""
        m = self.modelo
        if self._nd:
            ud = self._cola[self._k]
            self._cola[self._k] = self._u
            self._k = (self._k + 1) % self._nd
        else:
            ud = self._u
        x = self._x
        ud = min(max(ud, self._umin_i(x[1])), self._umax_i(x[1]))
        tf = -self._cf * x[1]
        nuevo = []
        for fila, bu, bf in zip(m.A, m.Bu, m.Bf, strict=True):
            acc = bu * ud + bf * tf
            for a, xi in zip(fila, x, strict=True):
                acc += a * xi
            nuevo.append(acc)
        self._angulo += m.ts * x[3]
        if self._angulo >= 2 * math.pi:
            self._angulo -= 2 * math.pi
        elif self._angulo < 0:
            self._angulo += 2 * math.pi
        self._x = nuevo

    def avanzar(self, dt: float) -> None:
        for _ in range(numero_de_pasos(dt, self.periodo)):
            self.paso()


# --- ajuste ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Ajuste:
    """Resultado del ajuste por mínimos cuadrados al escalón de la ec. (7)."""

    parametros: ParametrosMotor
    t: np.ndarray
    referencia: np.ndarray
    modelo: np.ndarray
    rms: float
    error_maximo: float
    r2: float


def escalon_continuo(
    p: ParametrosMotor,
    t: np.ndarray,
    con_retardo: bool = True,
    cero: bool = False,
    control: str = "armadura",
) -> np.ndarray:
    """Escalón de 1 V del modelo lineal (sin límite de corriente), con su retardo puro.

    ``cero`` agrega el factor (1 - s/13.39) de la ec. (7) a la salida; ``control="campo"``
    usa ``matrices_campo``.
    """
    A, bu, _, c = matrices(p) if control == "armadura" else matrices_campo(p)
    if cero:
        c = _salida_con_cero(A, c)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        _, y = sig.step((A, bu[:, None], c[None, :], np.zeros((1, 1))), T=t)
    tau = p.retardo if con_retardo else 0.0
    return np.interp(t - tau, t, y, left=0.0)


def ajustar(
    con_retardo: bool = True,
    duracion: float = 5.0,
    muestras: int = 5001,
    cero: bool = False,
    control: str = "armadura",
) -> Ajuste:
    """Mínimos cuadrados sobre el escalón de 1 V de la ec. (7) durante 5 s, como en la p. 36.

    Se ajustan Ka, Jm, k y Jl (en logaritmo) y, si ``con_retardo``, un retardo puro
    a la entrada. R, L, Kt, Ke, n e imax quedan fijos; bm, cs y bl valen cero
    porque el escalón no los distingue de la fuerza contraelectromotriz.

    Con ``cero`` el retardo se reemplaza por el factor (1 - s/13.39) de la ec. (7)
    en cascada, que no es físico pero da la misma forma que la ec. (7). Con
    ``control="campo"`` se ajusta el modelo de ``matrices_campo``.
    """
    con_retardo = con_retardo and not cero
    t = np.linspace(0.0, duracion, muestras)
    ref = escalon_continuo_ec7(t)
    base = parametros_ajustados()

    def armar(q: np.ndarray) -> ParametrosMotor:
        ka, jm, k, jl = np.exp(q[:4])
        tau = float(q[4]) if con_retardo else 0.0
        return replace(base, ka=ka, jm=jm, k=k, jl=jl, retardo=tau)

    q0 = np.log([10.0, 3e-5, 0.5, 0.02])
    if con_retardo:
        q0 = np.append(q0, 0.05)

    def escalon(p: ParametrosMotor) -> np.ndarray:
        return escalon_continuo(p, t, cero=cero, control=control)

    r = least_squares(lambda q: escalon(armar(q)) - ref, q0, xtol=1e-12)
    p = armar(r.x)
    y = escalon(p)
    e = y - ref
    return Ajuste(
        parametros=p,
        t=t,
        referencia=ref,
        modelo=y,
        rms=float(np.sqrt(np.mean(e**2))),
        error_maximo=float(np.max(np.abs(e))),
        r2=float(1 - np.sum(e**2) / np.sum((ref - ref.mean()) ** 2)),
    )


def escalon_continuo_ec7(t: np.ndarray) -> np.ndarray:
    """Escalón de 1 V de la ec. (7), la referencia del ajuste."""
    g = modelos.servo_velocidad()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        _, y = sig.step((list(g.num), list(g.den)), T=t)
    return y
