"""Quién pide el turno del banco remoto: revisa el permiso de Firebase y cuenta por persona.

El estudiante entra en la página con Google o GitHub y la página manda al banco
el permiso que firma Firebase (un JWT). El banco comprueba la firma con las claves
públicas de Google, así que no guarda ningún secreto para esto. Solo se aceptan esos
dos proveedores: con correo y contraseña cualquiera fabricaría cuentas y el tope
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
PROVEEDORES = ("google.com", "github.com")
HOLGURA_S = 60
# Un permiso con una clave desconocida no obliga a descargar las claves cada vez.
ESPERA_CLAVES_S = 60.0
VIGENCIA_CLAVES_S = 3600.0
CUPO_DIARIO_S = 3600.0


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
    """Segundos de turno que ha usado cada persona en el día."""

    limite_s: float = CUPO_DIARIO_S
    dia: str = ""
    usado: dict[str, float] = field(default_factory=dict)

    def _cambiar_dia(self, dia: str) -> None:
        if dia != self.dia:
            self.dia, self.usado = dia, {}

    def sumar(self, uid: str, dia: str, segundos: float) -> None:
        self._cambiar_dia(dia)
        self.usado[uid] = self.usado.get(uid, 0.0) + segundos

    def agotado(self, uid: str, dia: str) -> bool:
        self._cambiar_dia(dia)
        return self.usado.get(uid, 0.0) >= self.limite_s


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
