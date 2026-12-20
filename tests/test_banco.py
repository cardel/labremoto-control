"""El banco virtual sin red: cliente MQTT y simulador de mentira (scripts/banco_virtual.py)."""

import argparse
import http.client
import importlib.util
import io
from pathlib import Path
from types import SimpleNamespace

import pytest

from labremoto import identidad, remoto

RUTA = Path(__file__).resolve().parents[1] / "scripts" / "banco_virtual.py"
espec = importlib.util.spec_from_file_location("banco_virtual", RUTA)
bv = importlib.util.module_from_spec(espec)
espec.loader.exec_module(bv)


class Cliente:
    def __init__(self):
        self.mensajes = []

    def publish(self, tema, datos, qos=0, retain=False):
        self.mensajes.append((tema, datos.decode(), retain))

    def subscribe(self, *_a, **_k):
        pass

    def de(self, tema):
        return [m[1] for m in self.mensajes if m[0] == tema]


@pytest.fixture
def reloj(monkeypatch):
    r = SimpleNamespace(t=1000.0)
    monkeypatch.setattr(bv.time, "monotonic", lambda: r.t)
    return r


@pytest.fixture
def banco(tmp_path, reloj):
    args = argparse.Namespace(
        banco="b", archivo_trafico=str(tmp_path / "trafico.json"), limite_mb=1
    )
    b = bv.Banco(args, Cliente(), SimpleNamespace(stdin=io.StringIO()))
    b.al_conectar(b.cliente, None, None, 0)
    return b


def mandar(b, cid, texto):
    b.al_mensaje(None, None, SimpleNamespace(topic=f"lab/b/orden/{cid}", payload=texto.encode()))


def escrito(b):
    lineas = b.programa.stdin.getvalue().splitlines()
    b.programa.stdin.seek(0)
    b.programa.stdin.truncate()
    return lineas


def test_avisa_estado_y_turno_al_conectar_y_solo_al_cambiar(banco, reloj):
    for _ in range(5):
        banco.paso(reloj.t)
        reloj.t += 0.25
    assert banco.cliente.de("lab/b/estado") == ["en_linea"]
    assert banco.cliente.de("lab/b/turno") == ["LIBRE"]


def test_al_soltar_vuelven_los_ajustes_iniciales(banco, reloj):
    mandar(banco, "a", "PEDIR\nMODELO IDENT\nZM 3\nINICIO")
    assert escrito(banco) == ["MODELO IDENT", "ZM 3", "INICIO"]
    mandar(banco, "a", "SOLTAR")
    assert escrito(banco) == list(remoto.ORDENES_INICIALES)


def test_orden_que_llega_al_vencer_el_turno_para_el_motor(banco, reloj):
    mandar(banco, "a", "PEDIR\nINICIO")
    banco.paso(reloj.t)
    escrito(banco)
    reloj.t += remoto.INACTIVIDAD_S
    mandar(banco, "a", "ESTADO?")  # llega antes que el siguiente ciclo
    assert escrito(banco) == list(remoto.ORDENES_INICIALES)
    banco.paso(reloj.t)
    assert banco.cliente.de("lab/b/turno")[-1] == "LIBRE"


def test_quien_sigue_no_recibe_respuestas_del_anterior(banco, reloj):
    mandar(banco, "a", "PEDIR\nREF 99")
    reloj.t += remoto.INACTIVIDAD_S
    mandar(banco, "c", "PEDIR")
    banco.paso(reloj.t)
    assert banco.cliente.de("lab/b/salida/c") == ["OK PEDIR"]


def test_no_pasa_de_diez_mensajes_por_segundo(banco, reloj):
    """Muchos clientes pidiendo y soltando a la vez no sacan al banco del límite del broker."""
    mandar(banco, "a", "PEDIR")
    for k in range(400):  # 10 s de ataque
        for c in range(5):
            mandar(banco, f"x{k}-{c}", "PEDIR\nSOLTAR\nPEDIR\nSOLTAR")
        if k % 10 == 0:
            mandar(banco, "a", "ESTADO?")
            banco.salida.put("M 0 0 0 0")
            banco.paso(reloj.t)
        reloj.t += 0.025
    assert len(banco.cliente.mensajes) <= 100 + 10


def test_sin_cuota_se_avisa_sin_titular_y_se_levanta_al_cambiar_de_mes(banco, reloj, monkeypatch):
    monkeypatch.setattr(bv, "mes_actual", lambda: "2027-01")
    banco.presupuesto.sumar("2027-01", 1024 * 1024)
    banco.paso(reloj.t)
    mandar(banco, "a", "PEDIR")
    assert banco.cliente.de("lab/b/salida/a") == ["ERR sin cuota este mes"]
    monkeypatch.setattr(bv, "mes_actual", lambda: "2027-02")
    reloj.t += 1
    banco.paso(reloj.t)
    assert banco.cliente.de("lab/b/estado") == ["sin_cuota", "en_linea"]


def test_desconectado_no_publica(banco, reloj):
    banco.al_desconectar(None, None, None, 7)
    banco.paso(reloj.t)
    assert banco.cliente.mensajes == []


def test_ordenes_iniciales_pasan_la_revision():
    for orden in remoto.ORDENES_INICIALES:
        assert remoto.revisar_orden(orden, simulado=True) is None, orden


@pytest.fixture
def con_cuentas(banco, tmp_path):
    """El permiso de mentira es el nombre de la persona; "malo" no pasa."""

    class Verificador:
        def revisar(self, permiso):
            vence = bv.time.time() + 3600
            return (
                None
                if permiso == "malo"
                else identidad.Persona(permiso, permiso, "", "google.com", vence)
            )

    banco.verificador = Verificador()
    banco.args.archivo_turnos = str(tmp_path / "turnos.csv")
    return banco


def test_sin_cuenta_no_hay_turno(con_cuentas, reloj):
    mandar(con_cuentas, "a", "PEDIR\nINICIO")
    mandar(con_cuentas, "b", "ENTRAR malo")
    mandar(con_cuentas, "b", "PEDIR\nINICIO")
    assert con_cuentas.turnos.titular is None and escrito(con_cuentas) == []
    assert con_cuentas.cliente.de("lab/b/salida/a") == ["ERR falta entrar con tu cuenta"]


def test_con_cuenta_hay_turno_y_queda_anotado(con_cuentas, reloj):
    mandar(con_cuentas, "a", "ENTRAR ana")
    mandar(con_cuentas, "a", "PEDIR\nINICIO")
    assert con_cuentas.turnos.titular == "a" and escrito(con_cuentas) == ["INICIO"]
    reloj.t += 30
    mandar(con_cuentas, "a", "SOLTAR")
    fila = Path(con_cuentas.args.archivo_turnos).read_text().splitlines()[1]
    assert fila.split(",")[1:4] == ["30", "ana", "ana"]


def test_el_tope_diario_es_por_persona_y_no_por_pestana(con_cuentas, reloj):
    for k in range(3):
        mandar(con_cuentas, f"p{k}", "ENTRAR ana")
        mandar(con_cuentas, f"p{k}", "PEDIR")
        assert con_cuentas.turnos.titular == f"p{k}"
        for _ in range(12):
            reloj.t += 50
            mandar(con_cuentas, f"p{k}", "ESTADO?")
        reloj.t += identidad.ESPERA_TURNOS_S
    mandar(con_cuentas, "otra", "ENTRAR ana")
    mandar(con_cuentas, "otra", "PEDIR")
    assert con_cuentas.turnos.titular is None
    mandar(con_cuentas, "b", "ENTRAR beto")
    mandar(con_cuentas, "b", "PEDIR")
    assert con_cuentas.turnos.titular == "b"


def test_otra_pestana_no_se_salta_la_espera(con_cuentas, reloj):
    mandar(con_cuentas, "a", "ENTRAR ana")
    mandar(con_cuentas, "a", "PEDIR")
    mandar(con_cuentas, "a", "SOLTAR")
    reloj.t += 2
    mandar(con_cuentas, "b", "ENTRAR ana")
    mandar(con_cuentas, "b", "PEDIR")
    assert con_cuentas.turnos.titular is None


def test_el_turno_no_pasa_de_lo_que_queda_del_dia(con_cuentas, reloj):
    con_cuentas.cupo.sumar("ana", bv.dia_actual(), identidad.CUPO_DIARIO_S - 90)
    mandar(con_cuentas, "a", "ENTRAR ana")
    mandar(con_cuentas, "a", "PEDIR")
    assert con_cuentas.turnos.restante(reloj.t) == pytest.approx(90)
    mandar(con_cuentas, "a", "SOLTAR")
    mandar(con_cuentas, "b", "ENTRAR beto")
    mandar(con_cuentas, "b", "PEDIR")
    assert con_cuentas.turnos.restante(reloj.t) == remoto.DURACION_TURNO_S


def test_permiso_vencido_no_da_turno(con_cuentas, reloj, monkeypatch):
    mandar(con_cuentas, "a", "ENTRAR ana")
    hora = bv.time.time() + 3601
    monkeypatch.setattr(bv.time, "time", lambda: hora)
    mandar(con_cuentas, "a", "PEDIR")
    assert con_cuentas.turnos.titular is None


def test_claves_de_google_caidas_no_tumban_el_banco(con_cuentas, reloj):
    def caido(_permiso):
        raise OSError("sin red")

    con_cuentas.verificador.revisar = caido
    mandar(con_cuentas, "a", "ENTRAR ana")
    mandar(con_cuentas, "a", "PEDIR")
    assert con_cuentas.turnos.titular is None


def test_una_descarga_cortada_no_mata_el_hilo_de_red(con_cuentas, reloj):
    def cortado(_permiso):
        raise http.client.IncompleteRead(b"")

    con_cuentas.verificador.revisar = cortado
    mandar(con_cuentas, "a", "ENTRAR ana")
    assert con_cuentas.cliente.de("lab/b/salida/a") == ["ERR no se pudo comprobar tu cuenta"]


def test_disco_lleno_no_tumba_el_cierre_del_turno(con_cuentas, reloj, monkeypatch):
    def lleno(*_):
        raise OSError("disco lleno")

    monkeypatch.setattr(identidad, "anotar_turno", lleno)
    mandar(con_cuentas, "a", "ENTRAR ana")
    mandar(con_cuentas, "a", "PEDIR")
    mandar(con_cuentas, "a", "SOLTAR")
    assert con_cuentas.turnos.titular is None and "PARO" in escrito(con_cuentas)


def test_una_cuenta_no_llena_la_lista_de_personas(con_cuentas, reloj):
    for k in range(bv.MAX_PERSONAS + 10):
        mandar(con_cuentas, f"p{k}", "ENTRAR ana")
        reloj.t += 1
    assert len(con_cuentas.personas) == bv.PESTANAS_POR_PERSONA
    mandar(con_cuentas, "b", "ENTRAR beto")
    mandar(con_cuentas, "b", "PEDIR")
    assert con_cuentas.turnos.titular == "b"


def test_sin_cuenta_no_se_tapan_las_respuestas_de_los_demas(con_cuentas, reloj):
    for k in range(20):
        mandar(con_cuentas, f"x{k}", "PEDIR")
    mandar(con_cuentas, "a", "ENTRAR ana")
    assert con_cuentas.cliente.de("lab/b/salida/a") == ["OK ENTRAR"]
