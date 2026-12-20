"""Identidad del banco remoto con claves y permisos fabricados aquí (src/labremoto/identidad.py)."""

import datetime as dt
import json

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from labremoto import identidad

PROYECTO = "proyecto-prueba"
AHORA = 1_800_000_000.0


def par(kid):
    privada = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    publica = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(privada.public_key()))
    return privada, {**publica, "kid": kid, "use": "sig", "alg": "RS256"}


BUENA, JWK = par("k1")
AJENA, _ = par("k1")


@pytest.fixture(autouse=True)
def reloj(monkeypatch):
    class DateTime(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return dt.datetime.fromtimestamp(AHORA, tz)

    monkeypatch.setattr(jwt.api_jwt, "datetime", DateTime)


def permiso(clave=BUENA, kid="k1", alg="RS256", proveedor="google.com", **cambios):
    datos = {
        "iss": f"https://securetoken.google.com/{PROYECTO}",
        "aud": PROYECTO,
        "sub": "uid1",
        "iat": AHORA - 10,
        "exp": AHORA + 3600,
        "name": "Ana",
        "email": "ana@ejemplo.org",
        "firebase": {"sign_in_provider": proveedor},
        **cambios,
    }
    datos = {k: v for k, v in datos.items() if v is not None}
    return jwt.encode(datos, clave, algorithm=alg, headers={"kid": kid})


def verificador(descargas=None, reloj=lambda: AHORA):
    def descargar():
        if descargas is not None:
            descargas.append(1)
        return {"keys": [JWK]}

    return identidad.Verificador(PROYECTO, descargar, reloj)


def test_permiso_valido():
    p = verificador().revisar(permiso())
    assert (p.uid, p.nombre, p.correo, p.proveedor) == (
        "uid1",
        "Ana",
        "ana@ejemplo.org",
        "google.com",
    )
    assert p.vence == AHORA + 3600
    assert verificador().revisar(permiso(proveedor="github.com", name=None)).nombre == ""


@pytest.mark.parametrize(
    "malo",
    [
        {"clave": AJENA},
        {"kid": "otra"},
        {"clave": "x" * 32, "alg": "HS256"},
        {"clave": None, "alg": "none"},
        {"aud": "otro-proyecto"},
        {"iss": "https://securetoken.google.com/otro"},
        {"exp": AHORA - 120},
        {"iat": AHORA + 600},
        {"exp": None},
        {"sub": "a/b"},
        {"sub": ""},
        {"proveedor": "password"},
        {"proveedor": "anonymous"},
        {"firebase": "google.com"},
    ],
    ids=str,
)
def test_permiso_rechazado(malo):
    assert verificador().revisar(permiso(**malo)) is None


@pytest.mark.parametrize("texto", ["", "a", "a.b.c", "ñ.ñ.ñ", permiso()[:-8]])
def test_texto_que_no_es_permiso(texto):
    assert verificador().revisar(texto) is None


def test_claves_desconocidas_no_descargan_en_cada_intento():
    descargas, hora = [], [AHORA]
    v = verificador(descargas, lambda: hora[0])
    for _ in range(50):
        v.revisar(permiso(kid="otra"))
    assert len(descargas) == 1
    hora[0] += identidad.ESPERA_CLAVES_S
    v.revisar(permiso(kid="otra"))
    assert len(descargas) == 2


def test_cupo_por_dia():
    c = identidad.Cupo(limite_s=100)
    c.sumar("a", "lunes", 99)
    assert not c.agotado("a", "lunes")
    c.sumar("a", "lunes", 1)
    assert c.agotado("a", "lunes") and not c.agotado("b", "lunes")
    assert not c.agotado("a", "martes")


def test_registro_de_turnos(tmp_path):
    ruta = tmp_path / "datos" / "turnos.csv"
    p = identidad.Persona("u", '=HYPERLINK("x")\nDos', "a@b.co", "google.com", 0)
    identidad.anotar_turno(ruta, "2027-01-01 08:00:00", 12.4, p)
    identidad.anotar_turno(ruta, "2027-01-01 08:10:00", 5, p)
    filas = list(identidad.csv.reader(ruta.open(encoding="utf-8")))
    assert filas[0] == list(identidad.CABECERA) and len(filas) == 3
    assert filas[1][1] == "12" and filas[1][3] == '\'=HYPERLINK("x") Dos'
    assert ruta.stat().st_mode & 0o777 == 0o600
