"""Reglas del banco remoto, sin red: turnos, órdenes permitidas, límites de tasa y de tráfico.

El banco virtual de ``scripts/banco_virtual.py`` corre el firmware de PC en un
servidor, se conecta a un broker MQTT (EMQX Serverless en el diseño de 2026) y
atiende a un solo estudiante a la vez. Si algún día hay un banco con motor, el
ESP32 seguiría las mismas reglas. Este módulo concentra las decisiones que no dependen del
broker para poder probarlas sin red:

- quién tiene el turno, cuánto le queda y cuándo lo pierde por inactividad;
- qué órdenes del protocolo se aceptan desde internet y con qué límites;
- cuántos mensajes por segundo acepta de cada cliente;
- cuánto tráfico lleva el mes, para parar antes de agotar la capa gratuita.

Temas (``<b>`` es el nombre del banco, ``<id>`` el client ID del navegador):

=============================  ==================  ==========================================
Tema                           Publica             Contenido
=============================  ==================  ==========================================
``lab/<b>/orden/<id>``         el navegador        órdenes, una por línea, máximo 8 por mensaje
``lab/<b>/salida/<id>``        el banco            respuestas y líneas ``M`` del turno
``lab/<b>/turno``              el banco, retenido  ``TURNO <huella> <s>`` o ``LIBRE``
``lab/<b>/estado``             el banco, retenido  ``en_linea``, ``sin_cuota`` o ``desconectado``
=============================  ==================  ==========================================

Con las reglas de autorización de EMQX, el usuario de los estudiantes solo puede
publicar en ``lab/<b>/orden/${clientid}`` y leer ``lab/<b>/salida/${clientid}``,
así que nadie puede mandar órdenes ni leer muestras con el client ID de otro.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

DURACION_TURNO_S = 600.0
INACTIVIDAD_S = 60.0
MUESTRA_MIN_MS = 20
REF_MAX_V = 6.0
MAX_LINEAS_POR_MENSAJE = 8
MENSAJES_POR_S = 5.0
RAFAGA = 5
PRESUPUESTO_MES_BYTES = 700 * 1024 * 1024
# El broker cuenta lo que entra y lo que sale. Cada byte que publica el banco
# entra una vez y sale una vez hacia quien tiene el turno; 1.5 cubre TLS,
# WebSocket y las cabeceras de MQTT, que el banco no ve.
FACTOR_TRAFICO = 2.0 * 1.5

ORDENES_COMUNES = frozenset(
    {
        "PID",
        "KP",
        "KI",
        "KD",
        "REF",
        "RETARDO",
        "MODO",
        "MEDIDA",
        "FILTRO",
        "AW",
        "ZM",
        "MUESTRA",
        "INICIO",
        "PARO",
        "ESTADO?",
        "TIEMPOS?",
    }
)
# Solo tienen sentido con la planta simulada; en el banco real no se aceptan.
ORDENES_SIMULADO = frozenset({"DIST", "MODELO", "PPR", "RETMOTOR"})
# Del protocolo del turno, no del firmware.
ORDENES_TURNO = frozenset({"PEDIR", "SOLTAR"})


def huella(client_id: str) -> str:
    """FNV-1a de 32 bits en hexadecimal; la página calcula la misma (web/js/remoto.js)."""
    h = 0x811C9DC5
    for b in client_id.encode("utf-8"):
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return f"{h:08x}"


def revisar_orden(linea: str, simulado: bool) -> str | None:
    """Devuelve None si la orden se puede pasar al firmware, o el motivo del rechazo."""
    partes = linea.split()
    if not partes:
        return "vacia"
    nombre = partes[0].upper()
    permitidas = ORDENES_COMUNES | (ORDENES_SIMULADO if simulado else frozenset())
    if nombre not in permitidas:
        return f"{nombre} no se acepta en remoto"
    if nombre == "REF":
        try:
            v = float(partes[1])
        except (IndexError, ValueError):
            return "REF sin numero"
        if abs(v) > REF_MAX_V:
            return f"REF fuera de +-{REF_MAX_V:g} V"
    if nombre == "MUESTRA":
        try:
            ms = float(partes[1])
        except (IndexError, ValueError):
            return "MUESTRA sin numero"
        if ms < MUESTRA_MIN_MS:
            return f"MUESTRA menor que {MUESTRA_MIN_MS} ms"
    return None


@dataclass
class Turnos:
    """Un solo estudiante a la vez, con duración máxima y corte por inactividad."""

    duracion_s: float = DURACION_TURNO_S
    inactividad_s: float = INACTIVIDAD_S
    titular: str | None = None
    inicio: float = 0.0
    ultimo: float = 0.0

    def pedir(self, cid: str, ahora: float) -> bool:
        self.vencer(ahora)
        if self.titular is None:
            self.titular, self.inicio, self.ultimo = cid, ahora, ahora
            return True
        return self.titular == cid

    def soltar(self, cid: str) -> bool:
        if self.titular == cid:
            self.titular = None
            return True
        return False

    def actividad(self, cid: str, ahora: float) -> bool:
        """Registra una orden; devuelve True si el cliente tiene el turno."""
        self.vencer(ahora)
        if self.titular != cid:
            return False
        self.ultimo = ahora
        return True

    def restante(self, ahora: float) -> float:
        return max(0.0, self.inicio + self.duracion_s - ahora) if self.titular else 0.0

    def vencer(self, ahora: float) -> str | None:
        """Libera el turno vencido o inactivo y devuelve quién lo perdió."""
        if self.titular is None:
            return None
        if ahora - self.inicio >= self.duracion_s or ahora - self.ultimo >= self.inactividad_s:
            perdido, self.titular = self.titular, None
            return perdido
        return None

    def mensaje(self, ahora: float) -> str:
        if self.titular is None:
            return "LIBRE"
        return f"TURNO {huella(self.titular)} {self.restante(ahora):.0f}"


@dataclass
class LimiteTasa:
    """Cubeta de fichas por cliente: MENSAJES_POR_S sostenidos, RAFAGA de golpe."""

    tasa: float = MENSAJES_POR_S
    rafaga: int = RAFAGA
    cubetas: dict[str, tuple[float, float]] = field(default_factory=dict)

    def permitir(self, cid: str, ahora: float) -> bool:
        fichas, t = self.cubetas.get(cid, (float(self.rafaga), ahora))
        fichas = min(float(self.rafaga), fichas + (ahora - t) * self.tasa)
        if fichas < 1.0:
            self.cubetas[cid] = (fichas, ahora)
            return False
        self.cubetas[cid] = (fichas - 1.0, ahora)
        return True


@dataclass
class Presupuesto:
    """Tráfico estimado del mes en el broker, guardado en un archivo JSON."""

    archivo: Path
    limite: int = PRESUPUESTO_MES_BYTES
    factor: float = FACTOR_TRAFICO

    def _leer(self) -> dict:
        try:
            return json.loads(self.archivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def usado(self, mes: str) -> int:
        return int(self._leer().get(mes, 0))

    def sumar(self, mes: str, nbytes: int) -> int:
        datos = self._leer()
        datos[mes] = int(datos.get(mes, 0)) + int(nbytes * self.factor)
        self.archivo.parent.mkdir(parents=True, exist_ok=True)
        self.archivo.write_text(json.dumps(datos), encoding="utf-8")
        return datos[mes]

    def agotado(self, mes: str) -> bool:
        return self.usado(mes) >= self.limite


def separar(payload: bytes) -> list[str]:
    """Líneas de un mensaje de órdenes, sin vacías y con el tope por mensaje."""
    texto = payload.decode("utf-8", errors="replace")
    lineas = [x.strip() for x in texto.replace("\r", "").split("\n") if x.strip()]
    return lineas[:MAX_LINEAS_POR_MENSAJE]
