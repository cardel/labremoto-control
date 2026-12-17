"""Análisis de tiempo de respuesta del firmware ESP32 (prioridades fijas).

Calcula, sin UPPAAL, las mismas propiedades que piden las consultas de
`uppaal/plantilla_nucleo1.xml` y `uppaal/plantilla_nucleo0.xml`:

- Núcleo 1. Peor tiempo de respuesta de la tarea de control con la iteración
  de Joseph y Pandya (1986), ampliada con fluctuación de liberación y bloqueo
  como en Audsley, Burns, Richardson, Tindell y Wellings (1993):

      w = C_i + B_i + sum_{j en hp(i)} ceil((w + J_j) / T_j) C_j,   R_i = w + J_i

  La ISR del codificador entra como tarea esporádica de periodo mínimo igual
  a la separación mínima entre flancos, y el tick de FreeRTOS como tarea
  periódica de 1 ms. Las dos ISR son de nivel 1 y no se anidan entre sí: para
  la ISR del codificador el tick es bloqueo, no interferencia.
- Condición de no perder pulsos. Con ISR, el ESP32 guarda un solo bit de
  interrupción pendiente: un flanco que llega con el bit todavía puesto se
  funde con el anterior. Con el método de la tesis (muestreo de A cada Ts),
  se pierde un flanco si caben dos cambios de A entre dos muestras.
- Núcleo 0. Capacidad del enlace serie: bytes por muestra por muestras por
  segundo frente a baudios / 10 bytes por segundo (8N1), y ocupación de la
  cola de 64 muestras.

Unidad de tiempo: 0.1 us, la misma del modelo UPPAAL, para que los números se
comparen sin conversión. Todos los tiempos de ejecución son supuestos hasta
medirlos en el ESP32 (orden TIEMPOS? y pin de prueba); su origen está en
SUPUESTOS.

Uso: python3 verificacion/rta.py
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from fractions import Fraction

U = 10  # unidades de 0.1 us por microsegundo
INF = None  # respuesta sin cota (la iteración no converge)

# Valor (en 0.1 us salvo que se diga otra cosa) y de dónde sale.
SUPUESTOS: dict[str, tuple[int, str]] = {
    "TS": (30 * U, "Tesis, tabla 10: periodo del lazo de 30 us"),
    "C_CTRL": (
        11 * U,
        "Supuesto que cubre el servo y el motor. Camino estático en el binario del "
        "ESP32: tarea 194, Laboratorio::paso 447, ModeloMotor::paso 105, "
        "2 x fraccion 23 y tres __divsf3, sin double; unas 900 instrucciones, "
        "6 a 8 us a 240 MHz. En el PC el paso con motor cuesta 1.05 veces el del "
        "servo (tiempos_pc.txt); 10 us x 1.05, redondeado hacia arriba",
    ),
    "C_CTRL_MIN": (2 * U, "Supuesto del modelo UPPAAL"),
    "J": (1 * U, "Supuesto. Una vuelta de la espera activa con esp_timer_get_time()"),
    "C_ENC": (
        3 * U,
        "Supuesto. Entrada, salida y despacho de GPIO de ESP-IDF, unas 295 "
        "instrucciones, más 34 de isrCodificador",
    ),
    "C_ENC_MIN": (1 * U, "Supuesto del modelo UPPAAL"),
    "C_TICK": (
        3 * U,
        "Supuesto sin base: tick de FreeRTOS en el núcleo 1; no está en el modelo UPPAAL",
    ),
    "T_TICK": (1000 * U, "CONFIG_FREERTOS_HZ = 1000 de Arduino-ESP32 (vTaskDelay(1) = 1 ms)"),
    "C_PCNT": (1 * U, "Supuesto sin base: leer el contador PCNT en la tarea de control"),
    "B_CRIT": (
        0,
        "Supuesto: secciones con interrupciones apagadas en el núcleo 1; la cola "
        "ColaSpsc no las usa",
    ),
    "C_SER": (20 * U, "Supuesto. snprintf de una muestra 0.34 us en el PC, factor 60"),
    "DORMIR": (1000 * U, "vTaskDelay(1) de la tarea serie con el tick de 1 ms"),
    "BYTES_LINEA": (
        42,
        "bytes; formato 'M %.2f %.5f %.5f %.5f\\n' de Protocolo::formatearMuestra "
        "con t < 10^6 ms y valores de -99.99999 a 99.99999",
    ),
    "CAP_COLA": (64, "muestras; ColaSpsc<Muestra, 64> en main_esp32.cpp"),
    "PCNT_BITS": (16, "bits con signo del contador PCNT (manual técnico del ESP32, capítulo PCNT)"),
}

F_TESIS = 4591.4  # Hz, máximo medido en la tabla 4 de la tesis
# Cota pesimista: el máximo que mide el codificador (tabla 16, 6000 rpm) con 1024 pulsos por
# vuelta (por el nombre CB-1024). La planta no llega ahí: unos 4.6 kHz en la tabla 4.
F_PEOR = 1024 * 6000 / 60
APB_HZ = 80_000_000  # reloj APB del ESP32, base del filtro de pulsos del PCNT


def s(nombre: str) -> int:
    return SUPUESTOS[nombre][0]


def separacion_cuadratura(f_hz: float) -> int:
    """Separación mínima entre flancos de A o B en cuadratura x4, 1/(4 f), por
    debajo (más flancos, lado seguro). Igual que de_cuad() del guion UPPAAL."""
    return max(1, int(1e7 / (4 * f_hz)))


def semiperiodo_a(f_hz: float) -> int:
    """Semiperiodo de A, 1/(2 f). Igual que ha_tesis() del guion UPPAAL."""
    return max(1, int(1e7 / (2 * f_hz)))


# ---------------------------------------------------------------------------
# Análisis genérico


@dataclass(frozen=True)
class Tarea:
    """Tarea de prioridad fija. T es el periodo o la separación mínima."""

    nombre: str
    C: int
    T: int
    D: int | None = None
    J: int = 0
    B: int = 0

    @property
    def plazo(self) -> int:
        return self.T if self.D is None else self.D


def utilizacion(tareas: list[Tarea]) -> Fraction:
    return sum((Fraction(t.C, t.T) for t in tareas), Fraction(0))


def rta(tareas: list[Tarea], i: int) -> int | None:
    """Peor tiempo de respuesta de tareas[i]; la lista va de mayor a menor
    prioridad y las tareas son expropiables. None si la carga de las tareas de
    mayor prioridad es 1 o más (la iteración no converge)."""
    ti, hp = tareas[i], tareas[:i]
    if utilizacion(hp) >= 1:
        return INF
    w = ti.C + ti.B
    while True:
        w2 = ti.C + ti.B + sum(math.ceil((w + tj.J) / tj.T) * tj.C for tj in hp)
        if w2 == w:
            return w + ti.J
        w = w2


def rta_todas(tareas: list[Tarea]) -> list[int | None]:
    return [rta(tareas, i) for i in range(len(tareas))]


# ---------------------------------------------------------------------------
# Escenarios del núcleo 1


@dataclass(frozen=True)
class Escenario1:
    """Núcleo 1: tarea de control cada ts y medida del codificador.

    medida: 'tesis' (A muestreada en cada paso), 'isr' (cuadratura x4 con
    interrupción por flanco en A y B) o 'pcnt' (contador por hardware).
    limpia: 'fin' si el bit pendiente se limpia al terminar la ISR (lectura
    del modelo UPPAAL), 'inicio' si se limpia al entrar.
    """

    nombre: str
    medida: str
    f_hz: float
    ts: int = field(default_factory=lambda: s("TS"))
    tick: bool = False
    limpia: str = "fin"
    c_ctrl: int = field(default_factory=lambda: s("C_CTRL"))
    j: int = field(default_factory=lambda: s("J"))
    c_enc: int = field(default_factory=lambda: s("C_ENC"))
    c_tick: int = field(default_factory=lambda: s("C_TICK"))
    t_tick: int = field(default_factory=lambda: s("T_TICK"))
    c_pcnt: int = field(default_factory=lambda: s("C_PCNT"))
    b_crit: int = field(default_factory=lambda: s("B_CRIT"))

    @property
    def separacion(self) -> int:
        """Separación mínima entre eventos del codificador que ve la CPU."""
        if self.medida == "tesis":
            return semiperiodo_a(self.f_hz)
        return separacion_cuadratura(self.f_hz)

    @property
    def c_paso(self) -> int:
        """Tiempo de CPU de un paso de control. La espera activa J cuenta como
        ejecución, como en el modelo (invariante w <= C_CTRL + J)."""
        return self.c_ctrl + self.j + (self.c_pcnt if self.medida == "pcnt" else 0)

    def tareas(self) -> list[Tarea]:
        """Tareas del núcleo 1 de mayor a menor prioridad."""
        ts: list[Tarea] = []
        if self.medida == "isr":
            ts.append(Tarea("isr_codificador", self.c_enc, self.separacion))
        if self.tick:
            ts.append(Tarea("tick_freertos", self.c_tick, self.t_tick))
        ts.append(Tarea("control", self.c_paso, self.ts))
        return ts


@dataclass
class Resultado1:
    escenario: Escenario1
    r_control: int | None
    cumple_plazo: bool
    utilizacion: Fraction
    separacion: int
    ventana: int | None  # tiempo máximo con un evento sin atender
    pierde: bool
    detalle: str


def bloqueo_isr(e: Escenario1) -> int:
    """Lo que puede esperar la ISR del codificador antes de entrar: una ISR del
    mismo nivel ya en curso (el tick) o una sección crítica."""
    return max(e.b_crit, e.c_tick if e.tick else 0)


def analizar1(e: Escenario1) -> Resultado1:
    tareas = e.tareas()
    r = rta(tareas, len(tareas) - 1)
    cumple = r is not None and r <= e.ts
    u = utilizacion(tareas)
    sep = e.separacion
    if e.medida == "isr":
        b = bloqueo_isr(e)
        # 'fin': el bit sigue puesto hasta que la ISR termina.
        # 'inicio': solo mientras espera; si la ISR dura más que la separación
        # los flancos se acumulan sin cota y alguno espera más de sep.
        ventana = b + e.c_enc if e.limpia == "fin" else b
        pierde = sep < ventana or (e.limpia == "inicio" and e.c_enc > sep)
        detalle = (
            f"ISR: R = B + C = {b} + {e.c_enc} = {b + e.c_enc}, separación {sep}"
            f", limpia al {e.limpia}"
        )
    elif e.medida == "tesis":
        # Muestra en [0, J] tras cada liberación (más un tick si interrumpe
        # antes de la muestra): el hueco entre muestras llega a ts + J (+ C_TICK).
        hueco = e.ts + e.j + (e.c_tick if e.tick else 0)
        ventana = hueco
        pierde = sep < hueco
        detalle = f"tesis: semiperiodo de A {sep} frente a hueco máximo entre muestras {hueco}"
    else:  # pcnt
        flancos = math.ceil((e.ts + e.j) / separacion_cuadratura(e.f_hz)) + 1
        limite = 2 ** (s("PCNT_BITS") - 1) - 1
        ventana = None
        pierde = flancos > limite
        detalle = (
            f"PCNT: {flancos} flancos entre lecturas frente a {limite}; filtro de pulsos"
            f" por debajo de {filtro_pcnt_max(e.f_hz)} ciclos de APB"
        )
    return Resultado1(e, r, cumple, u, sep, ventana, pierde, detalle)


def filtro_pcnt_max(f_hz: float) -> int:
    """Ciclos de APB (80 MHz) del filtro de pulsos del PCNT por debajo de los
    cuales no se descarta un semiperiodo de A o B, 1/(2 f)."""
    return math.floor(APB_HZ / (2 * f_hz)) - 1


# ---------------------------------------------------------------------------
# Límites (las bisecciones del guion UPPAAL, aquí en forma cerrada)


def c_ctrl_max(e: Escenario1) -> int:
    """Mayor C_CTRL que deja R_control <= ts."""
    lo, hi = 0, e.ts
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if analizar1(replace(e, c_ctrl=mid)).cumple_plazo:
            lo = mid
        else:
            hi = mid - 1
    return lo


def c_enc_max(e: Escenario1) -> int:
    """Mayor duración de la ISR que no pierde flancos (limpia al terminar)."""
    return e.separacion - bloqueo_isr(e)


def f_max_tesis(e: Escenario1) -> float:
    """Mayor frecuencia de A sin perder flancos con el método de la tesis."""
    hueco = e.ts + e.j + (e.c_tick if e.tick else 0)
    return 1e7 / (2 * hueco)


# ---------------------------------------------------------------------------
# Núcleo 0: enlace serie


def bytes_linea(t_max_ms: float = 999_999.99, v_max: float = 99.99999) -> int:
    """Longitud de una línea 'M %.2f %.5f %.5f %.5f\\n' en el peor caso."""
    return len(f"M {t_max_ms:.2f} {-v_max:.5f} {-v_max:.5f} {-v_max:.5f}\n")


@dataclass(frozen=True)
class Escenario0:
    nombre: str
    periodo_muestra: int  # 0.1 us
    baudios: int
    bytes_linea: int = field(default_factory=lambda: s("BYTES_LINEA"))
    c_ser: int = field(default_factory=lambda: s("C_SER"))
    dormir: int = field(default_factory=lambda: s("DORMIR"))
    cap: int = field(default_factory=lambda: s("CAP_COLA"))
    solapa: bool = False  # True: la UART transmite mientras se formatea la siguiente

    @property
    def t_linea(self) -> int:
        """Transmisión de una línea, 10 bits por byte (8N1). Igual que T_LINEA
        del guion UPPAAL."""
        return round(self.bytes_linea * 10 / self.baudios * 1e7)

    @property
    def servicio(self) -> int:
        return max(self.c_ser, self.t_linea) if self.solapa else self.c_ser + self.t_linea


@dataclass
class Resultado0:
    escenario: Escenario0
    bytes_por_s: float
    capacidad_bytes_por_s: float
    carga: float  # servicio / periodo
    desborde: bool
    t_desborde_ms: float | None  # tiempo hasta llenar la cola si hay sobrecarga
    cota_cola: int | None


def analizar0(e: Escenario0) -> Resultado0:
    muestras_s = 1e7 / e.periodo_muestra
    bps = e.bytes_linea * muestras_s
    cap = e.baudios / 10
    carga = e.servicio / e.periodo_muestra
    desborde = e.servicio > e.periodo_muestra
    if desborde:
        crece = 1 / e.periodo_muestra - 1 / e.servicio  # muestras por 0.1 us
        t_ms = e.cap / crece / 1e4
        cota = None
    else:
        t_ms = None
        # Lo que llega mientras la tarea duerme un tick, más lo que llega mientras
        # atiende la primera; con servicio <= periodo la cola no crece después.
        cota = math.ceil((e.dormir + e.servicio) / e.periodo_muestra)
    return Resultado0(e, bps, cap, carga, desborde, t_ms, cota)


# ---------------------------------------------------------------------------
# Escenarios del informe


def escenarios1() -> list[Escenario1]:
    base = [
        Escenario1("tesis 4591 Hz, Ts 30 us", "tesis", F_TESIS),
        Escenario1("tesis 102.4 kHz, Ts 30 us", "tesis", F_PEOR),
        Escenario1("ISR 4591 Hz, Ts 30 us", "isr", F_TESIS),
        Escenario1("ISR 102.4 kHz, Ts 30 us", "isr", F_PEOR),
        Escenario1("PCNT 4591 Hz, Ts 30 us", "pcnt", F_TESIS),
        Escenario1("PCNT 102.4 kHz, Ts 30 us", "pcnt", F_PEOR),
        Escenario1("tesis 4591 Hz, PID 1 ms", "tesis", F_TESIS, ts=1000 * U),
        Escenario1("ISR 4591 Hz, PID 1 ms", "isr", F_TESIS, ts=1000 * U),
        Escenario1("ISR 102.4 kHz, PID 1 ms", "isr", F_PEOR, ts=1000 * U),
        Escenario1("PCNT 102.4 kHz, PID 1 ms", "pcnt", F_PEOR, ts=1000 * U),
    ]
    return base + [replace(e, nombre=e.nombre + ", con tick", tick=True) for e in base]


def escenarios0() -> list[Escenario0]:
    return [
        Escenario0("muestras 10 ms, 115200", 10_000 * U, 115200),
        Escenario0("muestras 1 ms, 115200", 1000 * U, 115200),
        Escenario0("muestras 1 ms, 921600", 1000 * U, 921600),
        Escenario0("muestras 1 ms, 115200, UART solapada", 1000 * U, 115200, solapa=True),
    ]


def _us(x: int | None) -> str:
    return "sin cota" if x is None else f"{x / U:g}"


def tabla1(resultados: list[Resultado1]) -> str:
    filas = [
        "| Escenario | U núcleo 1 | R control (us) | Plazo | Separación (us) "
        "| Ventana (us) | Pulsos |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in resultados:
        filas.append(
            f"| {r.escenario.nombre} | {float(r.utilizacion):.3f} | {_us(r.r_control)} | "
            f"{'cumple' if r.cumple_plazo else 'se vence'} | {_us(r.separacion)} | "
            f"{_us(r.ventana) if r.ventana is not None else 'no aplica'} | "
            f"{'se pierden' if r.pierde else 'sin pérdida'} |"
        )
    return "\n".join(filas)


def tabla0(resultados: list[Resultado0]) -> str:
    filas = [
        "| Escenario | B/s pedidos | B/s del enlace | Carga | Cola | Llena en |",
        "|---|---|---|---|---|---|",
    ]
    for r in resultados:
        filas.append(
            f"| {r.escenario.nombre} | {r.bytes_por_s:.0f} | {r.capacidad_bytes_por_s:.0f} | "
            f"{r.carga:.3f} | {'desborda' if r.desborde else f'<= {r.cota_cola}'} | "
            f"{f'{r.t_desborde_ms:.1f} ms' if r.t_desborde_ms else 'no se llena'} |"
        )
    return "\n".join(filas)


def limites() -> list[tuple[str, str]]:
    e_tesis = Escenario1("", "tesis", F_TESIS)
    e_isr = Escenario1("", "isr", F_TESIS)
    e_isr_p = Escenario1("", "isr", F_PEOR)
    return [
        ("C_CTRL máximo, tesis, Ts 30 us", f"{c_ctrl_max(e_tesis) / U:g} us"),
        ("C_CTRL máximo, ISR a 4591 Hz, Ts 30 us", f"{c_ctrl_max(e_isr) / U:g} us"),
        (
            "C_CTRL máximo, ISR a 4591 Hz, con tick",
            f"{c_ctrl_max(replace(e_isr, tick=True)) / U:g} us",
        ),
        ("C_ENC máximo sin perder flancos, 4591 Hz", f"<= {c_enc_max(e_isr) / U:g} us"),
        (
            "C_ENC máximo sin perder flancos, 4591 Hz, con tick",
            f"<= {c_enc_max(replace(e_isr, tick=True)) / U:g} us",
        ),
        ("C_ENC máximo sin perder flancos, 102.4 kHz", f"<= {c_enc_max(e_isr_p) / U:g} us"),
        ("f máxima de A con el método de la tesis", f"{f_max_tesis(e_tesis):.0f} Hz"),
        (
            "f máxima de A con el método de la tesis, con tick",
            f"{f_max_tesis(replace(e_tesis, tick=True)):.0f} Hz",
        ),
        ("Filtro PCNT máximo a 102.4 kHz", f"{filtro_pcnt_max(F_PEOR)} ciclos de APB"),
        ("Bytes de una línea de muestra en el peor caso", f"{bytes_linea()}"),
    ]


def main() -> None:
    print("## Núcleo 1\n")
    print(tabla1([analizar1(e) for e in escenarios1()]))
    print("\n## Núcleo 0\n")
    print(tabla0([analizar0(e) for e in escenarios0()]))
    print("\n## Límites\n")
    for k, v in limites():
        print(f"- {k}: {v}")


if __name__ == "__main__":
    main()
