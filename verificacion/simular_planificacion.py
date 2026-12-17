"""Simulador de eventos discretos de la planificación del ESP32.

Ejecuta con los mismos parámetros de rta.py lo que pasa en cada núcleo y mide
lo que el análisis acota:

- Núcleo 1: la tarea de control se libera cada ts, gasta la espera activa
  (hasta J) antes de muestrear A y B y luego el paso de control; la ISR del
  codificador y el tick de FreeRTOS no se interrumpen entre sí, se atienden
  en orden de llegada y expropian a la tarea de control. Un flanco que llega
  con el bit pendiente todavía puesto se pierde. Con el método de la tesis no
  hay ISR: se pierde un flanco cuando A cambia dos veces entre dos muestras.
- Núcleo 0: una muestra cada periodo en una cola de 64; la tarea serie duerme
  un tick cuando la cola está vacía y si no saca una muestra, la formatea y
  la transmite. Es el mismo autómata del modelo UPPAAL del núcleo 0.

A tiempos iguales se procesa primero lo que termina y después lo que llega,
que es la convención de rta.py (plazo cumplido si R <= D; pérdida si la
separación es menor que la ventana).

Los flancos llegan con la separación mínima (el peor caso de un esporádico) y
los tiempos de ejecución se toman en su máximo ('peor') o al azar entre el
mínimo y el máximo ('aleatorio'). Se corren varios hiperperiodos y varias
fases, incluida la liberación simultánea (instante crítico).

Uso: python3 verificacion/simular_planificacion.py
"""

from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import dataclass

import rta
from rta import Escenario0, Escenario1, U, s

TOPE = 4_000_000  # 0.4 s de simulación como máximo por corrida


@dataclass
class Observado1:
    r_max: int | None  # peor respuesta observada del control (None: no terminó ninguno)
    vencidos: int
    perdidos: int
    flancos: int
    ventana_max: int  # mayor tiempo con un evento del codificador sin atender
    trabajos: int
    duracion: int
    hiperperiodo: int


def hiperperiodo1(e: Escenario1) -> int:
    periodos = [e.ts]
    if e.medida in ("isr", "tesis"):
        periodos.append(e.separacion)
    if e.tick:
        periodos.append(e.t_tick)
    return math.lcm(*periodos)


def simular1(
    e: Escenario1,
    duracion: int,
    fase_enc: int = 0,
    fase_tick: int = 0,
    modo: str = "peor",
    semilla: int = 0,
) -> Observado1:
    rng = random.Random(semilla)

    def costo(maximo: int, minimo: int) -> int:
        return maximo if modo == "peor" else rng.randint(minimo, maximo)

    c_paso = e.c_ctrl + (e.c_pcnt if e.medida == "pcnt" else 0)
    c_paso_min = s("C_CTRL_MIN") + (e.c_pcnt if e.medida == "pcnt" else 0)
    sep = e.separacion
    hay_flancos_cpu = e.medida in ("isr", "tesis")
    inf = duracion + 1

    t = 0
    prox_lib = 0
    prox_flanco = fase_enc if hay_flancos_cpu else inf
    prox_tick = fase_tick if e.tick else inf
    cola_isr: deque[tuple[str, int]] = deque()
    isr: tuple[str, int, int] | None = None  # (tipo, llegada, fin)
    pendiente = False
    t_pendiente = 0
    trabajo: list | None = None  # [liberación, espera restante, paso restante, muestreado]
    cambios = 0
    r_max: int | None = None
    vencidos = perdidos = flancos = trabajos = ventana_max = 0

    def limpiar(ahora: int) -> None:
        nonlocal pendiente, ventana_max
        pendiente = False
        ventana_max = max(ventana_max, ahora - t_pendiente)

    def avanzar_trabajo(ahora: int) -> None:
        nonlocal trabajo, r_max, cambios
        if trabajo is None:
            return
        if trabajo[1] == 0 and not trabajo[3]:
            trabajo[3] = True  # muestra A y B
            cambios = 0
        if trabajo[3] and trabajo[2] == 0:
            r = ahora - trabajo[0]
            r_max = r if r_max is None else max(r_max, r)
            trabajo = None

    while True:
        candidatos = [prox_lib, prox_flanco, prox_tick]
        if isr is not None:
            candidatos.append(isr[2])
        elif trabajo is not None:
            candidatos.append(t + (trabajo[1] if trabajo[1] > 0 else trabajo[2]))
        tn = min(candidatos)
        if tn > duracion:
            break
        if isr is None and trabajo is not None:  # la tarea de control corre
            dt = tn - t
            usa = min(dt, trabajo[1])
            trabajo[1] -= usa
            if trabajo[1] == 0:
                if not trabajo[3]:
                    # la muestra ocurre al acabar la espera, antes de seguir
                    trabajo[3] = True
                    cambios = 0
                trabajo[2] -= min(dt - usa, trabajo[2])
        t = tn

        # 1. lo que termina
        if isr is not None and isr[2] == t:
            if isr[0] == "enc" and e.limpia == "fin":
                limpiar(t)
            isr = None
        if isr is None:
            avanzar_trabajo(t)

        # 2. lo que llega
        if prox_flanco == t:
            flancos += 1
            if e.medida == "tesis":
                cambios += 1
                if cambios >= 2:
                    perdidos += 1
            elif pendiente:
                perdidos += 1
            else:
                pendiente, t_pendiente = True, t
                cola_isr.append(("enc", t))
            prox_flanco += sep
        if prox_tick == t:
            cola_isr.append(("tick", t))
            prox_tick += e.t_tick
        if prox_lib == t:
            if trabajo is not None:
                vencidos += 1  # el paso anterior no ha terminado
            else:
                espera = costo(e.j, 0)
                trabajo = [t, espera, costo(c_paso, c_paso_min), False]
                trabajos += 1
            prox_lib += e.ts

        # 3. despacho de interrupciones
        if isr is None and cola_isr:
            tipo, llegada = cola_isr.popleft()
            if tipo == "enc":
                if e.limpia == "inicio":
                    limpiar(t)
                c = costo(e.c_enc, s("C_ENC_MIN"))
            else:
                c = costo(e.c_tick, e.c_tick // 3)
            isr = (tipo, llegada, t + c)
        if isr is None:
            avanzar_trabajo(t)

    if pendiente:
        ventana_max = max(ventana_max, t - t_pendiente)
    return Observado1(
        r_max, vencidos, perdidos, flancos, ventana_max, trabajos, duracion, hiperperiodo1(e)
    )


def campana1(
    e: Escenario1, hiperperiodos: int = 3, fases: int = 6, semilla: int = 1
) -> list[Observado1]:
    """Instante crítico (todo en 0), el tick justo antes de un flanco y fases
    al azar, en modo 'peor' y 'aleatorio'."""
    h = hiperperiodo1(e)
    dur = min(hiperperiodos * h, TOPE)
    dur = max(dur, 20 * e.ts)
    rng = random.Random(semilla)
    pares = [(0, 0), (1, 0)]
    for _ in range(fases):
        pares.append((rng.randrange(e.separacion), rng.randrange(e.t_tick)))
    salida = []
    for k, (fe, ft) in enumerate(pares):
        for modo in ("peor", "aleatorio"):
            salida.append(simular1(e, dur, fe, ft, modo, semilla + k))
    return salida


def resumen1(obs: list[Observado1]) -> dict:
    rs = [o.r_max for o in obs if o.r_max is not None]
    return dict(
        r_max=max(rs) if rs else None,
        alguno_sin_terminar=any(o.r_max is None for o in obs),
        vencidos=sum(o.vencidos for o in obs),
        perdidos=sum(o.perdidos for o in obs),
        flancos=sum(o.flancos for o in obs),
        ventana_max=max(o.ventana_max for o in obs),
        duracion=obs[0].duracion,
        hiperperiodo=obs[0].hiperperiodo,
    )


# ---------------------------------------------------------------------------
# Núcleo 0


@dataclass
class Observado0:
    cola_max: int
    descartadas: int
    producidas: int
    t_primer_desborde: int | None


def simular0(e: Escenario0, duracion: int, fase: int = 0) -> Observado0:
    """Autómatas Productor y Serie de plantilla_nucleo0.xml."""
    t = 0
    prox_m = fase if fase > 0 else e.periodo_muestra
    cola = cola_max = descartadas = producidas = 0
    primer = None
    prox_s = e.dormir  # la tarea serie duerme o atiende hasta prox_s y entonces mira la cola
    while True:
        tn = min(prox_m, prox_s)
        if tn > duracion:
            break
        t = tn
        if prox_s == t:  # termina de dormir o de atender: mira la cola
            if cola > 0:
                cola -= 1
                prox_s = t + e.servicio
            else:
                prox_s = t + e.dormir
        if prox_m == t:
            producidas += 1
            if cola == e.cap:
                descartadas += 1
                if primer is None:
                    primer = t
            else:
                cola += 1
            cola_max = max(cola_max, cola)
            prox_m += e.periodo_muestra
    return Observado0(cola_max, descartadas, producidas, primer)


def campana0(
    e: Escenario0, duracion: int = 5_000_000, fases: int = 8, semilla: int = 1
) -> list[Observado0]:
    rng = random.Random(semilla)
    fs = [0, 1, e.dormir] + [rng.randrange(1, e.periodo_muestra) for _ in range(fases)]
    return [simular0(e, duracion, f) for f in fs]


# ---------------------------------------------------------------------------


def _us(x: int | None) -> str:
    return "ninguno termina" if x is None else f"{x / U:g}"


def main() -> None:
    print("## Núcleo 1: análisis frente a simulación\n")
    print(
        "| Escenario | R análisis (us) | R simulado (us) | Vencidos | Pulsos análisis "
        "| Perdidos / flancos | Ventana análisis / simulada (us) | Simulado |"
    )
    print("|---|---|---|---|---|---|---|---|")
    for e in rta.escenarios1():
        a = rta.analizar1(e)
        r = resumen1(campana1(e))
        r_sim = r["r_max"]
        va = "no aplica" if a.ventana is None else f"{a.ventana / U:g}"
        vs = f"{r['ventana_max'] / U:g}" if e.medida == "isr" else "no aplica"
        hp = r["hiperperiodo"]
        n_hp = r["duracion"] / hp
        print(
            f"| {e.nombre} | {_us(a.r_control) if a.r_control else 'sin cota'} | "
            f"{_us(r_sim)} | {r['vencidos']} | "
            f"{'se pierden' if a.pierde else 'sin pérdida'} | "
            f"{r['perdidos']} / {r['flancos']} | {va} / {vs} | "
            f"{r['duracion'] / 1e4:g} ms, {n_hp:.2g} hiperperiodos |"
        )
    print("\n## Núcleo 0: análisis frente a simulación\n")
    print(
        "| Escenario | Desborda (análisis) | Cota de la cola | Cola máxima simulada "
        "| Descartadas / producidas | Primer descarte |"
    )
    print("|---|---|---|---|---|---|")
    for e in rta.escenarios0():
        a = rta.analizar0(e)
        obs = campana0(e)
        primeros = [o.t_primer_desborde for o in obs if o.t_primer_desborde is not None]
        print(
            f"| {e.nombre} | {'sí' if a.desborde else 'no'} | "
            f"{a.cota_cola if a.cota_cola is not None else 'no aplica'} | "
            f"{max(o.cola_max for o in obs)} | "
            f"{sum(o.descartadas for o in obs)} / {sum(o.producidas for o in obs)} | "
            f"{f'{min(primeros) / 1e4:.1f} ms' if primeros else 'nunca'} |"
        )


if __name__ == "__main__":
    main()
