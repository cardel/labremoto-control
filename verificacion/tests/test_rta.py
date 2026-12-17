"""Análisis de tiempo de respuesta: casos con resultado conocido y escenarios."""

from dataclasses import replace

import pytest
import rta
from rta import Escenario0, Escenario1, Tarea, U, analizar0, analizar1, rta_todas

# --- casos de libro ---------------------------------------------------------


def test_burns_wellings_tres_tareas():
    # Burns y Wellings, Real-Time Systems and Programming Languages: a (T 7, C 3),
    # b (T 12, C 3), c (T 20, C 5) en orden de prioridad dan R = 3, 6 y 20.
    ts = [Tarea("a", 3, 7), Tarea("b", 3, 12), Tarea("c", 5, 20)]
    assert rta_todas(ts) == [3, 6, 20]


def test_conjunto_armonico_con_utilizacion_uno():
    # (20, 5), (40, 10), (80, 40): U = 1 y aun así planificable; a mano,
    # R_c = 40 + 2*5 + 1*10 = 60 -> 40 + 3*5 + 2*10 = 75 -> 40 + 4*5 + 2*10 = 80.
    ts = [Tarea("a", 5, 20), Tarea("b", 10, 40), Tarea("c", 40, 80)]
    assert rta.utilizacion(ts) == 1
    assert rta_todas(ts) == [5, 15, 80]


def test_liu_layland_falla_pero_rta_pasa():
    # U = 0.5 + 0.4 = 0.9 supera la cota de Liu y Layland, 2(sqrt 2 - 1) = 0.828;
    # a mano, w = 4 + ceil(4/10)*5 = 9 -> 4 + ceil(9/10)*5 = 9 <= 10.
    ts = [Tarea("a", 5, 10), Tarea("b", 4, 10)]
    assert rta_todas(ts) == [5, 9]


def test_sobrecarga_no_converge():
    ts = [Tarea("isr", 3, 2), Tarea("control", 1, 30)]
    assert rta.rta(ts, 1) is None


def test_fluctuacion_de_liberacion():
    # Tindell: w = C + sum ceil((w + J_j)/T_j) C_j. Sin J: 3 + ceil(4/4) = 4.
    # Con J_a = 2: 3 + ceil(5/4) = 5 -> 3 + ceil(7/4) = 5.
    sin_j = [Tarea("a", 1, 4), Tarea("b", 3, 20)]
    con_j = [Tarea("a", 1, 4, J=2), Tarea("b", 3, 20)]
    assert rta.rta(sin_j, 1) == 4
    assert rta.rta(con_j, 1) == 5


def test_bloqueo():
    # B = 2: w = 5 + ceil(5/4) = 7 -> 5 + ceil(7/4) = 7.
    ts = [Tarea("a", 1, 4), Tarea("b", 3, 20, B=2)]
    assert rta.rta(ts, 1) == 7


def test_fluctuacion_propia_se_suma():
    ts = [Tarea("a", 1, 4), Tarea("b", 3, 20, J=5)]
    assert rta.rta(ts, 1) == 4 + 5


# --- escenarios: lo que el guion UPPAAL calculó a mano ----------------------


def _esc(nombre):
    return next(e for e in rta.escenarios1() if e.nombre == nombre)


@pytest.mark.parametrize(
    ("nombre", "r", "cumple", "pierde"),
    [
        # R sube 1 us con cada escenario al pasar C_CTRL de 10 a 11 us; los veredictos no cambian.
        ("tesis 4591 Hz, Ts 30 us", 120, True, False),
        ("tesis 102.4 kHz, Ts 30 us", 120, True, True),
        ("ISR 4591 Hz, Ts 30 us", 150, True, False),
        ("ISR 102.4 kHz, Ts 30 us", None, False, True),
        ("PCNT 4591 Hz, Ts 30 us", 130, True, False),
        ("PCNT 102.4 kHz, Ts 30 us", 130, True, False),
        ("tesis 4591 Hz, PID 1 ms", 120, True, True),
        ("ISR 4591 Hz, PID 1 ms", 150, True, False),
        ("ISR 102.4 kHz, PID 1 ms", None, False, True),
        ("PCNT 102.4 kHz, PID 1 ms", 130, True, False),
        ("ISR 4591 Hz, Ts 30 us, con tick", 180, True, False),
        ("PCNT 102.4 kHz, Ts 30 us, con tick", 160, True, False),
    ],
)
def test_escenarios_nucleo1(nombre, r, cumple, pierde):
    a = analizar1(_esc(nombre))
    assert a.r_control == r
    assert a.cumple_plazo is cumple
    assert a.pierde is pierde


def test_separaciones_iguales_al_guion_uppaal():
    assert rta.separacion_cuadratura(rta.F_TESIS) == 544
    assert rta.semiperiodo_a(rta.F_TESIS) == 1088
    assert rta.separacion_cuadratura(rta.F_PEOR) == 24
    assert rta.semiperiodo_a(rta.F_PEOR) == 48


def test_limites():
    e_tesis = Escenario1("", "tesis", rta.F_TESIS)
    e_isr = Escenario1("", "isr", rta.F_TESIS)
    assert rta.c_ctrl_max(e_tesis) == 290  # guion UPPAAL: 290
    assert rta.c_ctrl_max(e_isr) == 260  # guion UPPAAL: 260
    assert rta.c_enc_max(e_isr) == 544  # guion: 543; difiere solo en el empate
    assert rta.c_enc_max(Escenario1("", "isr", rta.F_PEOR)) == 24
    assert rta.f_max_tesis(e_tesis) == pytest.approx(1e6 / 62)


def test_limpia_al_inicio():
    e = Escenario1("", "isr", rta.F_TESIS, limpia="inicio")
    assert not analizar1(e).pierde
    assert analizar1(replace(e, f_hz=rta.F_PEOR)).pierde  # C_ENC 3 us > 2.4 us


def test_pcnt_filtro_y_desborde():
    assert rta.filtro_pcnt_max(rta.F_PEOR) == 389
    a = analizar1(Escenario1("", "pcnt", rta.F_PEOR, ts=1000 * U))
    assert not a.pierde  # 418 flancos por lectura, lejos de 32767


# --- núcleo 0 ---------------------------------------------------------------


def test_bytes_linea():
    assert rta.bytes_linea() == 42
    assert rta.bytes_linea(t_max_ms=6000.0, v_max=9.99999) == 37


@pytest.mark.parametrize(
    ("periodo_ms", "baudios", "desborde", "t_linea"),
    [(10, 115200, False, 36458), (1, 115200, True, 36458), (1, 921600, False, 4557)],
)
def test_serie(periodo_ms, baudios, desborde, t_linea):
    e = Escenario0("", periodo_ms * 1000 * U, baudios)
    assert e.t_linea == t_linea  # mismos T_LINEA que el guion UPPAAL
    assert analizar0(e).desborde is desborde


def test_capacidad_serie():
    a = analizar0(Escenario0("", 1000 * U, 115200))
    assert a.capacidad_bytes_por_s == 11520
    assert a.bytes_por_s == pytest.approx(42000)
    assert a.t_desborde_ms == pytest.approx(64 / (1 - 1 / 3.6658), rel=1e-3)
