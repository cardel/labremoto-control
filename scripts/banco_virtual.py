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
- cuenta el tráfico del mes y para todo al pasar de 700 MB (``--limite-mb``);
- al terminar cada turno para el motor y vuelve a los ajustes iniciales;
- solo da turno a quien entró con su cuenta (``ENTRAR <permiso>``), con 30 minutos al día
  por persona (``--minutos-persona``), 6 horas al día entre todos (``--horas-dia``) y 2
  minutos de espera entre turnos, y anota cada turno en ``--archivo-turnos``.
  Las reglas están en src/labremoto/identidad.py; ``--sin-identidad`` es para probar.

Termina con código 1 si el simulador se cae, para que systemd lo vuelva a arrancar.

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
import re
import secrets
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from labremoto import identidad, remoto

RAIZ = Path(__file__).resolve().parents[1]
PROGRAMA = RAIZ / "firmware" / ".pio" / "build" / "native" / "program"
PERIODO_PUBLICACION_S = 0.25
REPETIR_TURNO_S = 30.0
GUARDAR_S = 5.0
MAX_PERSONAS = 500
PESTANAS_POR_PERSONA = 3


def proyecto_de_la_pagina() -> str | None:
    """El proyecto de Firebase de web/remoto.config.js, para que página y banco coincidan."""
    texto = (RAIZ / "web" / "remoto.config.js").read_text(encoding="utf-8")
    hallado = re.search(r'projectId:\s*"([\w-]+)"', texto)
    return hallado.group(1) if hallado else None


def dia_actual() -> str:
    return time.strftime("%Y-%m-%d")


def mes_actual() -> str:
    return time.strftime("%Y-%m", time.gmtime())


class Banco:
    def __init__(
        self, args: argparse.Namespace, cliente, programa: subprocess.Popen, verificador=None
    ):
        self.args = args
        self.cliente = cliente
        self.programa = programa
        self.base = f"lab/{args.banco}"
        self.turnos = remoto.Turnos()
        self.verificador = verificador  # None: cualquiera con la clave del broker pide turno
        self.personas: dict[str, identidad.Persona] = {}
        self.cupo = identidad.Cupo()
        self.persona_turno: identidad.Persona | None = None
        self.hora_turno = ""
        self.tasa = remoto.LimiteTasa()
        # Las muestras gastan 4 mensajes por segundo; con estos dos topes el banco no
        # pasa de 9, por debajo de los 10 por cliente que permite EMQX Serverless.
        self.tasa_turno = remoto.LimiteTasa(tasa=2, rafaga=2)
        # Quien no ha entrado tiene su propio tope: no puede gastar las respuestas de los demás.
        self.tasa_ajenos = remoto.LimiteTasa(tasa=2, rafaga=2)
        self.tasa_anonimos = remoto.LimiteTasa(tasa=1, rafaga=1)
        self.presupuesto = remoto.Presupuesto(
            Path(args.archivo_trafico).expanduser(), limite=args.limite_mb * 1024 * 1024
        )
        self.salida: queue.Queue[str] = queue.Queue()
        self.respuestas: list[str] = []
        self.cerrojo = threading.RLock()
        self.conectado = False
        self.turno_publicado = ""
        self.turno_hora = 0.0
        self.estado_publicado = ""
        self.guardado = 0.0

    # MQTT. Los avisos de turno y de estado salen siempre del ciclo, que los
    # compara con lo último publicado; aquí solo se anota que hay que repetirlos.
    def publicar(self, tema: str, texto: str, retenido: bool = False, qos: int = 0) -> None:
        datos = texto.encode("utf-8")
        self.cliente.publish(tema, datos, qos=qos, retain=retenido)
        self.presupuesto.sumar(mes_actual(), len(datos) + len(tema))

    def al_conectar(self, cliente, _userdata, _flags, codigo, _props=None) -> None:
        if codigo != 0:
            print(f"el broker rechazó la conexión: {codigo}", file=sys.stderr)
            return
        cliente.subscribe(f"{self.base}/orden/+", qos=0)
        with self.cerrojo:
            self.turno_publicado = self.estado_publicado = ""
            self.conectado = True

    def al_desconectar(self, _cliente, _userdata, _flags, codigo, _props=None) -> None:
        self.conectado = False
        print(f"conexión cerrada: {codigo}", file=sys.stderr)

    def al_mensaje(self, _cliente, _userdata, msg) -> None:
        ahora = time.monotonic()
        cid = msg.topic.rsplit("/", 1)[-1]
        self.presupuesto.sumar(mes_actual(), len(msg.payload) + len(msg.topic))
        with self.cerrojo:
            if not self.tasa.permitir(cid, ahora):
                return
        lineas = remoto.separar(msg.payload)
        if lineas and lineas[0].startswith("ENTRAR "):
            # Puede descargar las claves de Google: va fuera del cerrojo para no frenar el ciclo.
            persona = self.identificar(lineas[0][len("ENTRAR ") :])
            with self.cerrojo:
                self.entrar(cid, persona, ahora)
            return
        with self.cerrojo:
            for linea in lineas:
                self.atender(cid, linea, ahora)

    # Identidad
    def identificar(self, permiso: str) -> identidad.Persona | None:
        if self.verificador is None:
            return None
        try:
            return self.verificador.revisar(permiso)
        except Exception as e:
            # Corre en el hilo de red de paho: una excepción sin atrapar lo mata y el banco
            # sigue en línea sin oír a nadie. Una descarga cortada, por ejemplo, lanza
            # http.client.IncompleteRead, que no es OSError.
            print(f"no se pudo comprobar el permiso: {type(e).__name__}: {e}", file=sys.stderr)
            return None

    def entrar(self, cid: str, persona: identidad.Persona | None, ahora: float) -> None:
        self.personas = {c: p for c, p in self.personas.items() if p.vence > time.time()}
        if persona:
            # Una cuenta ocupa pocos lugares: si abre más pestañas, sale la más vieja.
            propias = [c for c, p in self.personas.items() if p.uid == persona.uid and c != cid]
            for c in propias[: max(0, len(propias) - PESTANAS_POR_PERSONA + 1)]:
                del self.personas[c]
        if persona is None or len(self.personas) >= MAX_PERSONAS:
            self.responder(cid, "ERR no se pudo comprobar tu cuenta", ahora)
            return
        self.personas[cid] = persona
        self.responder(cid, "OK ENTRAR", ahora)

    def motivo_sin_turno(self, cid: str) -> str | None:
        if self.presupuesto.agotado(mes_actual()):
            return "sin cuota este mes"
        if self.verificador is None:
            return None
        persona = self.personas.get(cid)
        if persona is None or persona.vence <= time.time():
            return "falta entrar con tu cuenta"
        return self.cupo.motivo(persona.uid, dia_actual(), time.monotonic())

    # Órdenes
    def atender(self, cid: str, linea: str, ahora: float) -> None:
        # Va antes de mirar la orden: quien perdió el turno no deja su experimento andando.
        if self.turnos.vencer(ahora):
            self.restablecer()
        nombre = linea.split()[0].upper()
        if nombre == "PEDIR":
            nuevo = self.turnos.titular is None
            motivo = self.motivo_sin_turno(cid) if self.turnos.titular != cid else None
            if motivo:
                self.responder(cid, f"ERR {motivo}", ahora)
            elif self.turnos.pedir(cid, ahora):
                if nuevo:
                    self.persona_turno = persona = self.personas.get(cid)
                    # El turno no pasa de lo que le queda a la persona en el día.
                    self.turnos.duracion_s = remoto.DURACION_TURNO_S
                    if persona:
                        queda = self.cupo.restante(persona.uid, dia_actual())
                        self.turnos.duracion_s = min(remoto.DURACION_TURNO_S, queda)
                    self.hora_turno = time.strftime("%Y-%m-%d %H:%M:%S")
                self.responder(cid, "OK PEDIR", ahora)
            else:
                self.responder(cid, "ERR turno ocupado", ahora)
            return
        if nombre == "SOLTAR":
            if self.turnos.soltar(cid):
                self.restablecer()
                self.responder(cid, "OK SOLTAR", ahora)
            return
        if not self.turnos.actividad(cid, ahora):
            return  # sin turno: no se responde, para no gastar tráfico
        motivo = remoto.revisar_orden(linea, simulado=True)
        if motivo:
            self.responder(cid, f"ERR {motivo}", ahora)
            return
        self.escribir(linea)

    def restablecer(self) -> None:
        """Cierra el turno: para el experimento y deja los ajustes iniciales para quien siga."""
        if self.persona_turno:
            persona, self.persona_turno = self.persona_turno, None
            usado = min(time.monotonic() - self.turnos.inicio, self.turnos.duracion_s)
            self.cupo.sumar(persona.uid, dia_actual(), usado, time.monotonic())
            archivo = Path(self.args.archivo_turnos).expanduser()
            try:
                identidad.anotar_turno(archivo, self.hora_turno, usado, persona)
            except OSError as e:
                print(f"no se pudo anotar el turno: {e}", file=sys.stderr)
        for orden in remoto.ORDENES_INICIALES:
            self.escribir(orden)
        self.respuestas = []

    def escribir(self, linea: str) -> None:
        try:
            self.programa.stdin.write(linea + "\n")
            self.programa.stdin.flush()
        except (BrokenPipeError, ValueError):
            print("el simulador terminó", file=sys.stderr)

    def responder(self, cid: str, texto: str, ahora: float) -> None:
        if cid == self.turnos.titular:
            self.respuestas.append(texto)
            return
        conocido = self.verificador is None or cid in self.personas
        tasa = self.tasa_ajenos if conocido else self.tasa_anonimos
        if tasa.permitir("", ahora):
            self.publicar(f"{self.base}/salida/{cid}", texto)

    def avisar(self, ahora: float) -> None:
        """Publica el estado y el turno retenidos, solo cuando cambian."""
        estado = "sin_cuota" if self.presupuesto.agotado(mes_actual()) else "en_linea"
        if estado != self.estado_publicado:
            self.estado_publicado = estado
            self.publicar(f"{self.base}/estado", estado, retenido=True, qos=1)
            print(f"conectado; estado {estado}", file=sys.stderr)
        texto = self.turnos.mensaje(ahora)
        clave = texto.rsplit(" ", 1)[0]
        # Durante un turno se repite cada 30 s, para que quien llegue vea el tiempo que queda.
        vieja = self.turnos.titular and ahora - self.turno_hora >= REPETIR_TURNO_S
        if (clave != self.turno_publicado or vieja) and self.tasa_turno.permitir("", ahora):
            self.turno_publicado, self.turno_hora = clave, ahora
            self.publicar(f"{self.base}/turno", texto, retenido=True)

    # Ciclo
    def leer_programa(self) -> None:
        for linea in self.programa.stdout:
            self.salida.put(linea.rstrip("\n"))

    def paso(self, ahora: float) -> None:
        with self.cerrojo:
            if self.turnos.vencer(ahora):
                self.restablecer()
            if self.turnos.titular and self.presupuesto.agotado(mes_actual()):
                self.turnos.titular = None
                self.restablecer()
            lineas, self.respuestas = self.respuestas, []
            while not self.salida.empty():
                lineas.append(self.salida.get_nowait())
            if self.conectado:
                self.avisar(ahora)
                if self.turnos.titular and lineas:
                    self.publicar(f"{self.base}/salida/{self.turnos.titular}", "\n".join(lineas))
        if ahora - self.guardado >= GUARDAR_S:
            self.guardado = ahora
            self.presupuesto.guardar()

    def ciclo(self) -> None:
        while self.programa.poll() is None:
            time.sleep(PERIODO_PUBLICACION_S)
            self.paso(time.monotonic())


def interrumpir(_senal, _marco) -> None:
    raise KeyboardInterrupt


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--host", required=True, help="servidor del despliegue de EMQX")
    ap.add_argument("--puerto", type=int, default=8883)
    ap.add_argument("--banco", default="banco1")
    ap.add_argument("--ca", help="certificado de la CA del broker, si el sistema no la trae")
    ap.add_argument("--programa", default=str(PROGRAMA))
    ap.add_argument("--limite-mb", type=int, default=700)
    ap.add_argument("--archivo-trafico", default="~/.labremoto/trafico.json")
    ap.add_argument("--archivo-turnos", default="~/.labremoto/turnos.csv")
    ap.add_argument(
        "--proyecto", default=proyecto_de_la_pagina(), help="proyecto de Firebase de la página"
    )
    ap.add_argument(
        "--sin-identidad", action="store_true", help="da turno sin cuenta; solo para probar"
    )
    ap.add_argument("--minutos-persona", type=float, default=identidad.CUPO_DIARIO_S / 60)
    ap.add_argument("--horas-dia", type=float, default=identidad.CUPO_TOTAL_S / 3600)
    args = ap.parse_args()

    if not args.proyecto and not args.sin_identidad:
        print("falta el proyecto de Firebase (--proyecto)", file=sys.stderr)
        return 2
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
    # El sufijo aleatorio evita que otro cliente entre con el mismo client ID: el broker
    # desconectaría al banco.
    cliente = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"banco-{args.banco}-{secrets.token_hex(8)}",
        clean_session=True,
    )
    cliente.username_pw_set(usuario, clave)
    cliente.tls_set(ca_certs=args.ca)
    cliente.will_set(f"lab/{args.banco}/estado", "desconectado", qos=1, retain=True)
    verificador = None if args.sin_identidad else identidad.Verificador(args.proyecto)
    banco = Banco(args, cliente, programa, verificador)
    banco.cupo.limite_s = args.minutos_persona * 60
    banco.cupo.total_s = args.horas_dia * 3600
    banco.cupo.leer(Path(args.archivo_turnos).expanduser(), dia_actual())
    # La planta es el motor con freno (MODELO MOTOR), no la función de transferencia.
    banco.restablecer()
    cliente.on_connect = banco.al_conectar
    cliente.on_disconnect = banco.al_desconectar
    cliente.on_message = banco.al_mensaje
    # Con connect_async, loop_start también reintenta la primera conexión.
    cliente.reconnect_delay_set(min_delay=1, max_delay=60)
    cliente.connect_async(args.host, args.puerto, keepalive=60)
    signal.signal(signal.SIGTERM, interrumpir)
    cliente.loop_start()
    threading.Thread(target=banco.leer_programa, daemon=True).start()
    codigo = 1  # si el ciclo termina solo, el simulador se cayó
    try:
        banco.ciclo()
        print(f"el simulador terminó con código {programa.returncode}", file=sys.stderr)
    except KeyboardInterrupt:
        codigo = 0
    finally:
        with banco.cerrojo:
            banco.restablecer()
        if cliente.is_connected():
            aviso = cliente.publish(f"lab/{args.banco}/estado", "desconectado", qos=1, retain=True)
            aviso.wait_for_publish(2)
        cliente.disconnect()
        cliente.loop_stop()
        programa.terminate()
        banco.presupuesto.guardar()
    return codigo


if __name__ == "__main__":
    sys.exit(main())
