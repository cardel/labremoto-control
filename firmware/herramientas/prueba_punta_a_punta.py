#!/usr/bin/env python3
"""Prueba de punta a punta del nivel 1 de simulacion.

Arranca el firmware compilado para el PC (pio run -e native), le habla el
protocolo serie por un pseudo-terminal (o por stdin/stdout con --stdio),
corre el experimento de la seccion 5.4 de la tesis (control de velocidad,
escalon de 1 V, Kp = 0.03, Ki = 0.25, Kd = 0) y compara las muestras con
una simulacion independiente hecha aqui:

  - planta discretizada aqui con retencion de orden cero
    (scipy.signal.cont2discrete) desde la funcion de transferencia continua
    de web/modelos.json, con la realizacion de tf2ss sin equilibrar, de modo
    que no comparte coeficientes discretos con el firmware;
  - misma ley PID discreta y misma zona muerta y saturacion de entrada;
  - medida ideal (la salida del modelo), que es lo que hace MEDIDA IDEAL.

Con MEDIDA TESIS y MEDIDA CUAD la medida pasa por el codificador virtual y
el metodo de conteo, asi que se informa la diferencia y solo se exige que
la salida final quede a una cuenta (0.2 V) de la referencia.

Uso: python3 herramientas/prueba_punta_a_punta.py [--stdio] [--csv DIR]
Sale con codigo 0 si todas las comprobaciones pasan.
"""

import argparse
import json
import os
import pathlib
import select
import subprocess
import sys
import termios
import time
import warnings

import numpy as np
from scipy.signal import BadCoefficients, cont2discrete

# b2 = 6.027e-15 es despreciable y scipy avisa; se conserva por fidelidad.
warnings.filterwarnings("ignore", category=BadCoefficients)

RAIZ = pathlib.Path(__file__).resolve().parents[1]
PROGRAMA = RAIZ / ".pio" / "build" / "native" / "program"

MODELOS = json.loads((RAIZ.parent / "web" / "modelos.json").read_text(encoding="utf-8"))
SERVO = MODELOS["plantas"]["servo_velocidad"]
TS = SERVO["discreto"]["ts"]
NUM = SERVO["continuo"]["num"]  # ec. (7), p. 37: el termino en s es negativo
DEN = SERVO["continuo"]["den"]
KP, KI, KD = 0.03, 0.25, 0.0
REF = 1.0
DURACION = 6.0  # s
ZONA_MUERTA = MODELOS["zona_muerta"]
SAT_MIN, SAT_MAX = MODELOS["saturacion_entrada"]


class Enlace:
    """Lineas de texto sobre un descriptor (pty) o sobre los tubos del proceso."""

    def __init__(self, stdio):
        if stdio:
            self.p = subprocess.Popen(
                [str(PROGRAMA)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0
            )
            self.fin, self.fout = self.p.stdout.fileno(), self.p.stdin.fileno()
        else:
            self.p = subprocess.Popen([str(PROGRAMA), "--pty"], stderr=subprocess.PIPE, bufsize=0)
            linea = self.p.stderr.readline().decode().split()
            assert linea[0] == "PTY", linea
            fd = os.open(linea[1], os.O_RDWR | os.O_NOCTTY)
            attrs = termios.tcgetattr(fd)
            attrs[3] &= ~(termios.ECHO | termios.ICANON)
            termios.tcsetattr(fd, termios.TCSANOW, attrs)
            self.fin = self.fout = fd
        self.resto = b""

    def enviar(self, s):
        os.write(self.fout, (s + "\n").encode())

    def leer(self, espera=5.0):
        while b"\n" not in self.resto:
            r, _, _ = select.select([self.fin], [], [], espera)
            if not r:
                raise TimeoutError("sin respuesta del firmware")
            self.resto += os.read(self.fin, 65536)
        linea, self.resto = self.resto.split(b"\n", 1)
        return linea.decode().strip()

    def orden(self, s):
        self.enviar(s)
        while True:
            r = self.leer()
            if r.startswith("M "):
                continue
            if not r.startswith(("OK", "E ", "T ")):
                raise RuntimeError(f"{s!r} -> {r!r}")
            return r

    def cerrar(self):
        self.p.kill()
        self.p.wait()


def correr(enlace, medida):
    for o in (
        "PARO",
        "PLANTA SIM",
        f"MEDIDA {medida}",
        "MODO VELOCIDAD",
        f"PID {KP} {KI} {KD}",
        f"REF {REF}",
        "RETARDO 0",
        "MUESTRA 10",
        "AW 0",
        "ZM 0",
        "DIST 0",
        "FILTRO 0",
    ):
        enlace.orden(o)
    enlace.enviar("INICIO")
    muestras = []
    while True:
        r = enlace.leer()
        if r.startswith("OK") or r.startswith("LISTO"):
            continue
        assert r.startswith("M "), r
        t, ref, y, u = (float(x) for x in r.split()[1:])
        muestras.append((t, ref, y, u))
        if t >= DURACION * 1000:
            break
    tiempos = enlace.orden("PARO") and enlace.orden("TIEMPOS?")
    return np.array(muestras), tiempos


def referencia(t_ms):
    """Simulacion independiente: ZOH exacta, PID discreto, zona muerta."""
    A, B, C, D = (
        np.asarray(m) for m in __import__("scipy.signal", fromlist=["tf2ss"]).tf2ss(NUM, DEN)
    )
    Ad, Bd, Cd, _, _ = cont2discrete((A, B, C, D), TS, method="zoh")
    Ad = Ad.tolist()
    Bd = [b[0] for b in Bd.tolist()]
    Cd = Cd[0].tolist()
    x = [0.0, 0.0, 0.0]
    integral = 0.0
    e_prev = 0.0
    paso_us = 30
    pedidos = {round(t * 1000) for t in t_ms}
    salida = {}
    n = int(DURACION / TS) + 2
    for k in range(n):
        t_us = k * paso_us
        y = Cd[0] * x[0] + Cd[1] * x[1] + Cd[2] * x[2]
        e = REF - y
        integral += KI * TS * e
        d = KD * (e - e_prev) / TS if k > 0 else 0.0
        e_prev = e
        u = min(10.0, max(-10.0, KP * e + integral + d))
        if t_us in pedidos:
            salida[t_us] = (y, u)
        v = 0.0 if -ZONA_MUERTA < u < ZONA_MUERTA else min(SAT_MAX, max(SAT_MIN, u))
        x = [Ad[i][0] * x[0] + Ad[i][1] * x[1] + Ad[i][2] * x[2] + Bd[i] * v for i in range(3)]
    return np.array([salida[round(t * 1000)] for t in t_ms])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stdio", action="store_true", help="usar stdin/stdout en vez de un pty")
    ap.add_argument("--csv", default=None, help="carpeta donde guardar las corridas")
    args = ap.parse_args()
    if not PROGRAMA.exists():
        sys.exit(f"falta {PROGRAMA}: corre antes `pio run -e native`")

    enlace = Enlace(args.stdio)
    assert enlace.leer().startswith("LISTO")
    estado = enlace.orden("ESTADO?")
    print("firmware:", estado)
    ok = True
    resultados = {}
    try:
        for medida in ("IDEAL", "TESIS", "CUAD"):
            t0 = time.time()
            m, tiempos = correr(enlace, medida)
            resultados[medida] = (m, tiempos, time.time() - t0)
    finally:
        enlace.cerrar()

    t_ms = resultados["IDEAL"][0][:, 0]
    ref_sim = referencia(t_ms)
    for medida, (m, tiempos, dur) in resultados.items():
        y, u = m[:, 2], m[:, 3]
        ey = np.abs(y - ref_sim[:, 0])
        eu = np.abs(u - ref_sim[:, 1])
        final = y[t_ms >= 5000].mean()
        print(
            f"{medida:6s} muestras={len(m)} final(5-6 s)={final:.4f} V "
            f"max|y-y_ref|={ey.max():.5f} rms={np.sqrt((ey**2).mean()):.5f} "
            f"max|u-u_ref|={eu.max():.5f}  [{dur:.2f} s de reloj]  {tiempos}"
        )
        if medida == "IDEAL":
            ok &= ey.max() < 1e-3 and eu.max() < 1e-3
        else:
            ok &= abs(final - REF) <= 0.2
        if args.csv:
            d = pathlib.Path(args.csv)
            d.mkdir(parents=True, exist_ok=True)
            np.savetxt(
                d / f"escalon_{medida.lower()}.csv",
                np.column_stack([m, ref_sim]),
                delimiter=",",
                fmt="%.6f",
                header="t_ms,ref,y,u,y_referencia,u_referencia",
                comments="",
            )
    print("RESULTADO:", "PASA" if ok else "FALLA")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
