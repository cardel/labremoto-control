"""Quién pide el turno del banco remoto: revisa el permiso de Firebase y cuenta por persona.

El estudiante entra en la página con Google, GitHub o Microsoft y la página manda al banco
el permiso que firma Firebase (un JWT). El banco comprueba la firma con las claves
públicas de Google, así que no guarda ningún secreto para esto. Solo se aceptan esos
proveedores: con correo y contraseña cualquiera fabricaría cuentas y el tope
diario por persona no serviría.

Pide PyJWT con cryptography: ``pip install -e ".[remoto]"``.
"""

from __future__ import annotations

import csv
import json
import os
import re
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

CLAVES_URL = (
    "https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com"
)
PROVEEDORES = ("google.com", "github.com", "microsoft.com")
HOLGURA_S = 60
# Un permiso con una clave desconocida no obliga a descargar las claves cada vez.
ESPERA_CLAVES_S = 60.0
VIGENCIA_CLAVES_S = 3600.0
CUPO_DIARIO_S = 1800.0  # por persona
CUPO_TOTAL_S = 6 * 3600.0  # entre todos
ESPERA_TURNOS_S = 120.0  # entre dos turnos de la misma persona
TURNO_MIN_S = 30.0  # con menos no vale la pena dar el turno


@dataclass(frozen=True)
class Persona:
    uid: str
    nombre: str
    correo: str
    proveedor: str
    vence: float  # hora Unix en que vence el permiso


def descargar_claves() -> dict:
    with urllib.request.urlopen(CLAVES_URL, timeout=5) as r:
        return json.load(r)


class Verificador:
    """Devuelve la Persona de un permiso válido, o None."""

    def __init__(self, proyecto: str, descargar=descargar_claves, reloj=time.time):
        self.proyecto = proyecto
        self.descargar = descargar
        self.reloj = reloj
        self.claves: dict = {}
        self.descarga = float("-inf")

    def _clave(self, kid: str):
        import jwt

        edad = self.reloj() - self.descarga
        if edad >= VIGENCIA_CLAVES_S or (kid not in self.claves and edad >= ESPERA_CLAVES_S):
            self.descarga = self.reloj()
            juego = jwt.PyJWKSet.from_dict(self.descargar())
            self.claves = {k.key_id: k.key for k in juego.keys}
        return self.claves.get(kid)

    def revisar(self, permiso: str) -> Persona | None:
        import jwt

        try:
            clave = self._clave(str(jwt.get_unverified_header(permiso).get("kid")))
            if clave is None:
                return None
            datos = jwt.decode(
                permiso,
                clave,
                algorithms=["RS256"],
                audience=self.proyecto,
                issuer=f"https://securetoken.google.com/{self.proyecto}",
                leeway=HOLGURA_S,
                options={"require": ["exp", "iat", "aud", "iss", "sub"]},
            )
        except jwt.PyJWTError:
            return None
        firebase = datos.get("firebase")
        proveedor = firebase.get("sign_in_provider") if isinstance(firebase, dict) else None
        if proveedor not in PROVEEDORES or not re.fullmatch(r"[\w-]{1,128}", datos["sub"]):
            return None
        return Persona(
            uid=datos["sub"],
            nombre=str(datos.get("name") or "")[:120],
            correo=str(datos.get("email") or "")[:200],
            proveedor=proveedor,
            vence=float(datos["exp"]),
        )


@dataclass
class Cupo:
    """Segundos de turno usados en el día, por persona y entre todos."""

    limite_s: float = CUPO_DIARIO_S
    total_s: float = CUPO_TOTAL_S
    espera_s: float = ESPERA_TURNOS_S
    dia: str = ""
    usado: dict[str, float] = field(default_factory=dict)
    ultimo: dict[str, float] = field(default_factory=dict)  # cuándo terminó su último turno

    def _cambiar_dia(self, dia: str) -> None:
        if dia != self.dia:
            self.dia, self.usado = dia, {}

    def sumar(self, uid: str, dia: str, segundos: float, ahora: float | None = None) -> None:
        self._cambiar_dia(dia)
        self.usado[uid] = self.usado.get(uid, 0.0) + segundos
        if ahora is not None:
            self.ultimo[uid] = ahora

    def restante(self, uid: str, dia: str) -> float:
        """Lo que le queda hoy a la persona, sin pasar de lo que queda entre todos."""
        self._cambiar_dia(dia)
        propio = self.limite_s - self.usado.get(uid, 0.0)
        return max(0.0, min(propio, self.total_s - sum(self.usado.values())))

    def motivo(self, uid: str, dia: str, ahora: float) -> str | None:
        """Por qué la persona no puede pedir turno, o None."""
        self._cambiar_dia(dia)
        if self.total_s - sum(self.usado.values()) < TURNO_MIN_S:
            return "el banco ya completó sus horas de hoy"
        if self.restante(uid, dia) < TURNO_MIN_S:
            return f"ya usaste tus {self.limite_s / 60:.0f} minutos de hoy"
        falta = self.ultimo.get(uid, float("-inf")) + self.espera_s - ahora
        if falta > 0:
            return f"espera {falta:.0f} s para pedir otro turno"
        return None

    def leer(self, archivo: Path, dia: str) -> None:
        """Recupera lo usado hoy del registro de turnos, para que reiniciar no lo ponga en cero."""
        self._cambiar_dia(dia)
        if not archivo.exists():
            return
        with open(archivo, newline="", encoding="utf-8") as f:
            for fila in csv.DictReader(f):
                if (fila.get("inicio") or "").startswith(dia):
                    try:
                        self.sumar(fila["uid"].lstrip("'"), dia, float(fila["duracion_s"]))
                    except (KeyError, TypeError, ValueError, AttributeError):
                        continue  # una línea dañada no impide arrancar


CABECERA = ("inicio", "duracion_s", "uid", "nombre", "correo", "proveedor")


def anotar_turno(archivo: Path, inicio: str, duracion_s: float, persona: Persona) -> None:
    """Agrega un turno al registro, un CSV con permisos 600 fuera del repositorio."""

    def celda(texto: str) -> str:
        # Una hoja de cálculo ejecutaría un nombre que empiece por = + - @.
        texto = " ".join(texto.split())
        return "'" + texto if texto[:1] in ("=", "+", "-", "@") else texto

    archivo.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(archivo, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    with open(fd, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if f.tell() == 0:
            w.writerow(CABECERA)
        w.writerow(
            [inicio, round(duracion_s)]
            + [celda(x) for x in (persona.uid, persona.nombre, persona.correo, persona.proveedor)]
        )
