"""Reglas del banco remoto: turnos, órdenes, tasa y tráfico (src/labremoto/remoto.py)."""

import re
import threading
from pathlib import Path

import pytest

from labremoto import remoto

RAIZ = Path(__file__).resolve().parents[1]


def test_huella_igual_a_la_de_la_pagina():
    # Valores de FNV-1a de 32 bits; web/js/remoto.js implementa la misma función.
    assert remoto.huella("") == "811c9dc5"
    assert remoto.huella("a") == "e40c292c"
    js = (RAIZ / "web" / "js" / "remoto.js").read_text(encoding="utf-8")
    assert "0x811c9dc5" in js.lower() and "0x01000193" in js.lower()


def test_un_turno_a_la_vez():
    t = remoto.Turnos(duracion_s=600, inactividad_s=60)
    assert t.pedir("a", 0)
    assert not t.pedir("b", 1)
    assert t.pedir("a", 2)  # pedirlo otra vez no lo pierde
    assert t.actividad("a", 3) and not t.actividad("b", 3)
    assert t.mensaje(3).startswith(f"TURNO {remoto.huella('a')} ")
    assert t.soltar("a") and t.titular is None
    assert t.mensaje(4) == "LIBRE"


def test_turno_vence_por_tiempo_y_por_inactividad():
    t = remoto.Turnos(duracion_s=600, inactividad_s=60)
    t.pedir("a", 0)
    assert t.vencer(59) is None
    assert t.vencer(60) == "a"
    t.pedir("b", 100)
    for s in range(150, 750, 50):
        t.actividad("b", s)
    assert t.titular is None  # a los 600 s de turno se suelta aunque siga activo
    assert t.restante(750) == 0


@pytest.mark.parametrize(
    "linea, simulado, ok",
    [
        ("PID 0.03 0.25 0", False, True),
        ("REF 2", False, True),
        ("REF -6", False, True),
        ("REF 7", False, False),
        ("REF", False, False),
        ("MUESTRA 10", False, False),
        ("MUESTRA 20", False, True),
        ("PLANTA SIM", True, False),
        ("DIST 5", True, True),
        ("DIST 5", False, False),
        ("INICIO", False, True),
        ("ESTADO?", False, True),
        ("REF nan", False, False),
        ("MUESTRA nan", False, False),
        ("MUESTRA inf", False, False),
        ("PID 0.03 nan 0", False, False),
        ("PID 0.03 0.25", False, False),
        ("KP 1e300", False, False),
        ("RETARDO -1", False, False),
        ("DIST 11", True, False),
    ],
)
def test_ordenes_permitidas(linea, simulado, ok):
    assert (remoto.revisar_orden(linea, simulado) is None) == ok


def test_limite_de_tasa():
    lim = remoto.LimiteTasa(tasa=5, rafaga=5)
    assert all(lim.permitir("a", 0) for _ in range(5))
    assert not lim.permitir("a", 0)
    assert lim.permitir("b", 0)  # cada cliente tiene su cubeta
    assert lim.permitir("a", 0.2)  # 0.2 s a 5 por segundo devuelven una ficha
    assert not lim.permitir("a", 0.2)


def test_presupuesto_del_mes(tmp_path):
    p = remoto.Presupuesto(tmp_path / "trafico.json", limite=1000, factor=3.0)
    assert not p.agotado("2027-01")
    p.sumar("2027-01", 300)
    assert p.usado("2027-01") == 900
    p.sumar("2027-01", 50)
    assert p.agotado("2027-01")
    assert not p.agotado("2027-02")


def test_presupuesto_sobrevive_al_reinicio(tmp_path):
    ruta = tmp_path / "datos" / "trafico.json"
    p = remoto.Presupuesto(ruta, factor=1.0)
    p.sumar("2027-01", 300)
    p.guardar()
    assert remoto.Presupuesto(ruta).usado("2027-01") == 300
    assert [x.name for x in ruta.parent.iterdir()] == ["trafico.json"]


@pytest.mark.parametrize("texto", ["", '{"2027-01": 3', "[]", '{"2027-01": null}'])
def test_presupuesto_ilegible_no_cuenta_desde_cero(tmp_path, texto):
    ruta = tmp_path / "trafico.json"
    ruta.write_text(texto)
    with pytest.raises(ValueError):
        remoto.Presupuesto(ruta)


def test_presupuesto_desde_varios_hilos(tmp_path):
    p = remoto.Presupuesto(tmp_path / "t.json", factor=1.0)
    hilos = [
        threading.Thread(target=lambda: [p.sumar("m", 1) for _ in range(5000)]) for _ in range(4)
    ]
    for h in hilos:
        h.start()
    for h in hilos:
        p.guardar()
        h.join()
    assert p.usado("m") == 20000


def test_limite_de_tasa_olvida_clientes_viejos():
    lim = remoto.LimiteTasa()
    for k in range(5000):
        lim.permitir(str(k), k * 0.01)
    assert len(lim.cubetas) <= remoto.MAX_CUBETAS + 1


def test_separar_lineas_con_tope():
    texto = "\n".join(f"REF {k}" for k in range(12)).encode()
    assert remoto.separar(texto) == [f"REF {k}" for k in range(8)]
    assert remoto.separar(b"  \r\nPARO\r\n") == ["PARO"]


def test_la_pagina_no_guarda_claves():
    # La clave del broker la escribe el estudiante; no va en el repositorio.
    for ruta in ("web/js/remoto.js", "web/index.html"):
        texto = (RAIZ / ruta).read_text(encoding="utf-8")
        assert not re.search(r"password\s*:\s*['\"][^'\"]+['\"]", texto), ruta
