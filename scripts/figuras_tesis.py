"""Regenera las figuras principales de la tesis con los modelos de labremoto.

Uso: .venv/bin/python scripts/figuras_tesis.py [directorio]   (por defecto figuras/)
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from labremoto import PIDDiscreto, crear_planta, lazo_abierto, lazo_cerrado
from labremoto import datos_tesis as d
from labremoto import modelos as m
from labremoto import motor as mo


def escalon(destino: Path) -> Path:
    """Figura 27 (p. 37): escalón de 1 V con retardo de 1 s, 5 s de corrida."""
    c = lazo_abierto(crear_planta("servo_velocidad"), 1.0, 5.0, t_escalon=1.0)
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    ax.plot(c.t, c.y, label="modelo (7), discreto a 30 us")
    ax.plot(c.t, c.u, "--", label="entrada")
    ax.plot(1.0 + d.FIG27_TIEMPO_PICO_S, d.FIG27_PICO_V, "o", label="pico leído de la fig. 27")
    ax.axhline(d.FIG27_FINAL_V, color="gray", lw=0.8, ls=":", label="final leído de la fig. 27")
    ax.set(xlabel="tiempo (s)", ylabel="velocidad (V)", title="Servo: escalón de 1 V")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    return _guardar(fig, destino / "escalon_servo.png")


def bode_servo(destino: Path) -> Path:
    """Figura 29 (p. 39) y tabla 5 (p. 38), con la frecuencia en Hz."""
    g = m.servo_velocidad()
    f = np.logspace(-2, 2, 800)
    h = g.respuesta(2 * np.pi * f)
    tabla = np.array([fila for fila in d.TABLA5 if fila[1] > 0])
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(6.4, 5.4), sharex=True)
    a1.semilogx(f, 20 * np.log10(np.abs(h)), label="modelo (7)")
    a1.semilogx(tabla[:, 0], 20 * np.log10(tabla[:, 1]), "o", ms=3, label="tabla 5")
    a1.set(ylabel="magnitud (dB)", title="Servo: respuesta en frecuencia")
    a1.legend(fontsize=8)
    a2.semilogx(f, np.degrees(np.unwrap(np.angle(h))))
    a2.set(xlabel="frecuencia (Hz)", ylabel="fase (grados)")
    for a in (a1, a2):
        a.grid(alpha=0.3, which="both")
    return _guardar(fig, destino / "bode_servo.png")


def bode_filtro(destino: Path) -> Path:
    """Tabla 7 (p. 43) frente al filtro de la figura 32 (p. 41) y la ec. (10) (p. 42)."""
    f = np.logspace(1, 4, 600)
    tabla = np.array(d.TABLA7)
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    for modelo, etiqueta in (
        (m.filtro_componentes(), "componentes de la fig. 32"),
        (m.filtro_ec10(), "ec. (10) impresa"),
    ):
        ax.semilogx(f, np.abs(modelo.respuesta(2 * np.pi * f)), label=etiqueta)
    ax.semilogx(tabla[:, 0], tabla[:, 1], "o", ms=3, label="tabla 7 (Vpp con 1 Vpp)")
    ax.set(
        xlabel="frecuencia (Hz)",
        ylabel="ganancia",
        title="Filtro Butterworth de cuarto orden",
        xlim=(10, 1e4),
    )
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=8)
    return _guardar(fig, destino / "bode_filtro.png")


def pid_velocidad(destino: Path) -> Path:
    """Figuras 72 y 73 (p. 83): PI de la p. 82 en el lazo de velocidad."""
    pid = PIDDiscreto(**d.PID_VELOCIDAD_TESIS)
    no_lineal = lazo_cerrado(crear_planta("servo_velocidad"), pid, 1.0, 10.0)
    planta = crear_planta("servo_velocidad")
    planta._entrada = None
    lineal = lazo_cerrado(planta, pid, 1.0, 10.0)
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    ax.plot(lineal.t, lineal.y, label="modelo (7) lineal")
    ax.plot(no_lineal.t, no_lineal.y, label="con zona muerta y saturación")
    ax.plot(
        d.FIG72_TIEMPO_PRIMER_MAXIMO_S, d.FIG72_PRIMER_MAXIMO, "s", label="fig. 72, primer máximo"
    )
    ax.plot(
        [d.FIG73_TIEMPO_PRIMER_MAXIMO_S, d.FIG73_TIEMPO_PICO_S],
        [d.FIG73_PRIMER_MAXIMO, d.FIG73_PICO],
        "o",
        label="fig. 73, dos primeros máximos (no concuerda con la 72)",
    )
    ax.axhline(1.0, color="gray", lw=0.8)
    ax.set(
        xlabel="tiempo (s)",
        ylabel="velocidad (V)",
        title="PI de la tesis: Kp = 0.03, Ki = 0.25, escalón de 1 V",
    )
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    return _guardar(fig, destino / "pid_velocidad.png")


def estatica_y_disturbio(destino: Path) -> Path:
    """Tabla 4 (p. 35) con la estática del modelo, y tabla 6 con la ec. (8) (p. 40)."""
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.0, 3.6))
    u = np.linspace(-2.2, 2.2, 441)
    k = m.servo_velocidad().ganancia_dc()
    a1.plot(u, [k * m.no_linealidad_servo(x) for x in u], label="ganancia DC x estática")
    for tabla, signo in ((d.TABLA4_POSITIVA, 1), (d.TABLA4_NEGATIVA, -1)):
        t = np.array(tabla)
        a1.plot(t[:, 0], signo * t[:, 1] * m.VOLTIOS_POR_HZ, "o", ms=3, color="C1")
    a1.set(xlabel="entrada (V)", ylabel="velocidad (V)", title="Tabla 4: zona muerta y saturación")
    x = np.linspace(1, 10, 200)
    a2.plot(x, [m.velocidad_maxima_disturbio(v) for v in x], label="ec. (8)")
    a2.plot(*np.array(d.TABLA6_POSITIVA).T, "o", ms=3, label="tabla 6, Vin > 0")
    a2.plot(
        np.array(d.TABLA6_NEGATIVA)[:, 0],
        -np.array(d.TABLA6_NEGATIVA)[:, 1],
        "s",
        ms=3,
        label="tabla 6, Vin < 0 (valor absoluto)",
    )
    a2.set(xlabel="freno", ylabel="velocidad máxima (V)", title="Tabla 6: disturbio")
    for a in (a1, a2):
        a.grid(alpha=0.3)
        a.legend(fontsize=8)
    return _guardar(fig, destino / "estatica_y_disturbio.png")


def motor_ajuste(destino: Path) -> Path:
    """Escalón de la ec. (7) frente al motor físico ajustado: retardo, cero o ninguno."""
    con = mo.ajustar()
    sin = mo.ajustar(con_retardo=False)
    cero = mo.ajustar(con_retardo=False, cero=True)
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    ax.plot(con.t, con.referencia, "k", lw=2.2, alpha=0.35, label="ec. (7)")
    ax.plot(
        con.t,
        con.modelo,
        label=f"motor con retardo de {con.parametros.retardo * 1e3:.0f} ms (RMS {con.rms:.3f} V)",
    )
    ax.plot(sin.t, sin.modelo, "--", label=f"motor sin retardo (RMS {sin.rms:.3f} V)")
    ax.plot(
        cero.t, cero.modelo, ":", label=f"motor con el factor (1 - s/13.39) (RMS {cero.rms:.4f} V)"
    )
    ax.set(xlabel="tiempo (s)", ylabel="velocidad (V)", title="Motor DC ajustado al escalón de 1 V")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    return _guardar(fig, destino / "motor_ajuste.png")


def motor_freno(destino: Path) -> Path:
    """Velocidad final con la entrada saturada y corriente, freno de 1 a 10 (tabla 6, ec. 8)."""
    xs = np.arange(1, 11)
    v, i = [], []
    for x in xs:
        p = mo.PlantaMotor(ts=1e-3)
        p.disturbio = float(x)
        p.aplicar(5.0)
        p.avanzar(40.0)
        v.append(p.leer())
        i.append(p.corriente)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.6, 3.6))
    xx = np.linspace(1, 10, 200)
    a1.plot(xx, [m.velocidad_maxima_disturbio(x) for x in xx], label="ec. (8)")
    a1.plot(*np.array(d.TABLA6_POSITIVA).T, "o", ms=3, label="tabla 6, Vin > 0")
    a1.plot(xs, v, "x", label="motor, entrada saturada, 40 s")
    a1.set(xlabel="freno", ylabel="velocidad (V)", title="Velocidad máxima con el freno")
    a2.plot(xs, i, "x-", label="motor")
    a2.axhline(mo.CORRIENTE_MAXIMA_A, color="gray", ls=":", label="2 A, tabla 15")
    a2.set(xlabel="freno", ylabel="corriente (A)", title="Corriente de armadura")
    for a in (a1, a2):
        a.grid(alpha=0.3)
        a.legend(fontsize=8)
    return _guardar(fig, destino / "motor_freno.png")


def _guardar(fig, ruta: Path) -> Path:
    fig.tight_layout()
    fig.savefig(ruta, dpi=120)
    plt.close(fig)
    return ruta


def main(argv: list[str]) -> None:
    destino = Path(argv[1]) if len(argv) > 1 else Path("figuras")
    destino.mkdir(parents=True, exist_ok=True)
    funciones = (
        escalon,
        bode_servo,
        bode_filtro,
        pid_velocidad,
        estatica_y_disturbio,
        motor_ajuste,
        motor_freno,
    )
    for funcion in funciones:
        print(funcion(destino))


if __name__ == "__main__":
    main(sys.argv)
