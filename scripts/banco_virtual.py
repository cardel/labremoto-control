#!/usr/bin/env python3
"""Banco virtual: el firmware de PC detrás de un broker MQTT, como planta del laboratorio remoto.

Arranca el simulador de PC (``pio run -e native``) en tiempo real y lo conecta
a un broker MQTT con TLS, por ejemplo EMQX Serverless. Atiende las órdenes que
llegan por ``lab/<banco>/orden/<client ID>`` de quien tiene el turno y devuelve
las respuestas y las muestras por ``lab/<banco>/salida/<client ID>``. Es la planta
de la pestaña Motor con freno remoto de la página. Las reglas están en
src/labremoto/remoto.py. Corre en un computador o en una VM de Google Cloud
(docs/remoto-emqx.md, con la unidad de systemd scripts/labremoto-banco.service).

Límites que aplica, para quedarse en la capa gratuita del broker:

- un estudiante a la vez, 10 minutos por turno, y lo suelta tras 60 s sin órdenes;
- 5 mensajes por segundo por cliente, 8 órdenes por mensaje, MUESTRA de 20 ms o más
  y REF de 6 V o menos;
- publica cada 250 ms (4 mensajes por segundo; EMQX Serverless permite 10);
- cuenta el tráfico del mes y para todo al pasar de 700 MB (``--limite-mb``).

La contraseña se lee de la variable EMQX_CLAVE, nunca de la línea de órdenes ni
de un archivo del repositorio.

Uso:
  pip install -e ".[remoto]"
  (cd firmware && pio run -e native)
  export EMQX_USUARIO=banco1 EMQX_CLAVE='...'
  python3 scripts/banco_virtual.py --host <servidor de EMQX> --banco banco1
"""

from __future__ import annotations

import argparse
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

from labremoto import remoto

RAIZ = Path(__file__).resolve().parents[1]
PROGRAMA = RAIZ / "firmware" / ".pio" / "build" / "native" / "program"
PERIODO_PUBLICACION_S = 0.25


def mes_actual() -> str:
    return time.strftime("%Y-%m", time.gmtime())


class Banco:
    def __init__(self, args: argparse.Namespace, cliente, programa: subprocess.Popen):
        self.args = args
        self.cliente = cliente
        self.programa = programa
        self.base = f"lab/{args.banco}"
        self.turnos = remoto.Turnos()
        self.tasa = remoto.LimiteTasa()
        self.presupuesto = remoto.Presupuesto(
            Path(args.archivo_trafico).expanduser(), limite=args.limite_mb * 1024 * 1024
        )
        self.salida: queue.Queue[str] = queue.Queue()
        self.respuestas: list[str] = []
        self.cerrojo = threading.Lock()
        self.turno_publicado = ""

    # MQTT
    def publicar(self, tema: str, texto: str, retenido: bool = False) -> None:
        datos = texto.encode("utf-8")
        self.cliente.publish(tema, datos, qos=0, retain=retenido)
        self.presupuesto.sumar(mes_actual(), len(datos) + len(tema))

    def al_conectar(self, cliente, _userdata, _flags, codigo, _props=None) -> None:
        if codigo != 0:
            print(f"el broker rechazó la conexión: {codigo}", file=sys.stderr)
            return
        cliente.subscribe(f"{self.base}/orden/+", qos=0)
        estado = "sin_cuota" if self.presupuesto.agotado(mes_actual()) else "en_linea"
        cliente.publish(f"{self.base}/estado", estado, qos=1, retain=True)
        self.publicar_turno(forzar=True)
        print(f"conectado; estado {estado}", file=sys.stderr)

    def al_mensaje(self, _cliente, _userdata, msg) -> None:
        ahora = time.monotonic()
        cid = msg.topic.rsplit("/", 1)[-1]
        self.presupuesto.sumar(mes_actual(), len(msg.payload) + len(msg.topic))
        if not self.tasa.permitir(cid, ahora):
            return
        with self.cerrojo:
            for linea in remoto.separar(msg.payload):
                self.atender(cid, linea, ahora)

    # Órdenes
    def atender(self, cid: str, linea: str, ahora: float) -> None:
        nombre = linea.split()[0].upper()
        if nombre == "PEDIR":
            if self.presupuesto.agotado(mes_actual()):
                self.responder(cid, "ERR sin cuota este mes")
            elif self.turnos.pedir(cid, ahora):
                self.responder(cid, "OK PEDIR")
            else:
                self.responder(cid, "ERR turno ocupado")
            self.publicar_turno()
            return
        if nombre == "SOLTAR":
            if self.turnos.soltar(cid):
                self.escribir("PARO")
                self.responder(cid, "OK SOLTAR")
            self.publicar_turno()
            return
        if not self.turnos.actividad(cid, ahora):
            return  # sin turno: no se responde, para no gastar tráfico
        motivo = remoto.revisar_orden(linea, simulado=True)
        if motivo:
            self.responder(cid, f"ERR {motivo}")
            return
        self.escribir(linea)

    def escribir(self, linea: str) -> None:
        try:
            self.programa.stdin.write(linea + "\n")
            self.programa.stdin.flush()
        except (BrokenPipeError, ValueError):
            print("el simulador terminó", file=sys.stderr)

    def responder(self, cid: str, texto: str) -> None:
        if cid == self.turnos.titular:
            self.respuestas.append(texto)
        else:
            self.publicar(f"{self.base}/salida/{cid}", texto)

    def publicar_turno(self, forzar: bool = False) -> None:
        texto = self.turnos.mensaje(time.monotonic())
        # Solo se republica al cambiar de titular, no cada segundo del contador.
        clave = texto.rsplit(" ", 1)[0]
        if forzar or clave != self.turno_publicado:
            self.turno_publicado = clave
            self.publicar(f"{self.base}/turno", texto, retenido=True)

    # Ciclo
    def leer_programa(self) -> None:
        for linea in self.programa.stdout:
            self.salida.put(linea.rstrip("\n"))

    def ciclo(self) -> None:
        while self.programa.poll() is None:
            time.sleep(PERIODO_PUBLICACION_S)
            ahora = time.monotonic()
            with self.cerrojo:
                lineas = self.respuestas
                self.respuestas = []
                while not self.salida.empty():
                    lineas.append(self.salida.get_nowait())
                if self.turnos.vencer(ahora):
                    self.escribir("PARO")
                    self.publicar_turno()
                if self.presupuesto.agotado(mes_actual()) and self.turnos.titular:
                    self.escribir("PARO")
                    self.turnos.titular = None
                    self.publicar_turno()
                    self.cliente.publish(f"{self.base}/estado", "sin_cuota", qos=1, retain=True)
                titular = self.turnos.titular
            if titular and lineas:
                self.publicar(f"{self.base}/salida/{titular}", "\n".join(lineas))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--host", required=True, help="servidor del despliegue de EMQX")
    ap.add_argument("--puerto", type=int, default=8883)
    ap.add_argument("--banco", default="banco1")
    ap.add_argument("--ca", help="certificado de la CA del broker, si el sistema no la trae")
    ap.add_argument("--programa", default=str(PROGRAMA))
    ap.add_argument("--limite-mb", type=int, default=700)
    ap.add_argument("--archivo-trafico", default="~/.labremoto/trafico.json")
    args = ap.parse_args()

    usuario = os.environ.get("EMQX_USUARIO", args.banco)
    clave = os.environ.get("EMQX_CLAVE")
    if not clave:
        print("falta la variable de entorno EMQX_CLAVE", file=sys.stderr)
        return 2
    if not Path(args.programa).exists():
        print(f"no existe {args.programa}: (cd firmware && pio run -e native)", file=sys.stderr)
        return 2

    import paho.mqtt.client as mqtt  # dependencia opcional: pip install -e ".[remoto]"

    programa = subprocess.Popen(
        [args.programa, "--tiempo-real"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    cliente = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2, client_id=f"banco-{args.banco}", clean_session=True
    )
    cliente.username_pw_set(usuario, clave)
    cliente.tls_set(ca_certs=args.ca)
    cliente.will_set(f"lab/{args.banco}/estado", "desconectado", qos=1, retain=True)
    banco = Banco(args, cliente, programa)
    # La planta es el motor con freno (MODELO MOTOR), no la función de transferencia.
    banco.escribir("MODELO MOTOR")
    cliente.on_connect = banco.al_conectar
    cliente.on_message = banco.al_mensaje
    cliente.connect(args.host, args.puerto, keepalive=60)
    cliente.loop_start()
    threading.Thread(target=banco.leer_programa, daemon=True).start()
    try:
        banco.ciclo()
    except KeyboardInterrupt:
        pass
    finally:
        banco.escribir("PARO")
        cliente.publish(f"lab/{args.banco}/estado", "desconectado", qos=1, retain=True)
        cliente.loop_stop()
        cliente.disconnect()
        programa.terminate()
    return 0


if __name__ == "__main__":
    sys.exit(main())
