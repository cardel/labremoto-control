"""El simulador de eventos discretos contra el análisis de tiempo de respuesta."""

from dataclasses import replace

import pytest
import rta
import simular_planificacion as sim
from rta import Escenario1, U


@pytest.mark.parametrize("e", rta.escenarios1(), ids=lambda e: e.nombre)
def test_simulacion_respeta_el_analisis(e):
    a = rta.analizar1(e)
    r = sim.resumen1(sim.campana1(e))
    if a.r_control is not None:
        assert r["r_max"] <= a.r_control
        assert r["vencidos"] == 0
    if e.medida in ("isr", "tesis"):
        assert (r["perdidos"] > 0) is a.pierde
    else:
        assert r["perdidos"] == 0
    if e.medida == "isr":
        assert r["ventana_max"] <= a.ventana


@pytest.mark.parametrize(
    "e",
    [e for e in rta.escenarios1() if rta.analizar1(e).r_control is not None],
    ids=lambda e: e.nombre,
)
def test_instante_critico_alcanza_la_cota(e):
    # Con todo liberado en 0 y costos máximos, la respuesta simulada es la del
    # análisis: la cota es exacta, no solo segura.
    obs = sim.simular1(e, max(20 * e.ts, 2 * e.t_tick), 0, 0, "peor")
    assert obs.r_max == rta.analizar1(e).r_control


def test_sobrecarga_de_isr_vence_el_plazo_de_30_us():
    e = Escenario1("", "isr", rta.F_PEOR)
    obs = sim.simular1(e, 100_000, 0, 0, "peor")
    assert obs.vencidos > 0 and obs.perdidos > 0


@pytest.mark.parametrize(("c_enc", "pierde"), [(544, False), (545, True)])
def test_empate_en_la_ventana(c_enc, pierde):
    # Misma convención en los dos: termina antes de que llegue lo siguiente.
    e = Escenario1("", "isr", rta.F_TESIS, c_enc=c_enc)
    assert rta.analizar1(e).pierde is pierde
    assert (sim.simular1(e, 200_000, 0, 0, "peor").perdidos > 0) is pierde


@pytest.mark.parametrize("f", [rta.F_TESIS, rta.F_PEOR])
def test_limpia_al_inicio(f):
    e = Escenario1("", "isr", f, limpia="inicio")
    r = sim.resumen1(sim.campana1(e))
    assert (r["perdidos"] > 0) is rta.analizar1(e).pierde


def test_tesis_justo_por_debajo_y_por_encima_del_limite():
    e = Escenario1("", "tesis", rta.F_TESIS, j=0)  # hueco exacto de Ts
    ts = e.ts
    debajo = replace(e, f_hz=1e7 / (2 * (ts + 2)))  # semiperiodo Ts + 2
    encima = replace(e, f_hz=1e7 / (2 * (ts - 2)))  # semiperiodo Ts - 2
    assert not rta.analizar1(debajo).pierde and rta.analizar1(encima).pierde
    assert sim.simular1(debajo, 500_000, 1).perdidos == 0
    assert sim.simular1(encima, 500_000, 1).perdidos > 0


@pytest.mark.parametrize("e", rta.escenarios0(), ids=lambda e: e.nombre)
def test_serie_simulada(e):
    a = rta.analizar0(e)
    obs = sim.campana0(e)
    assert any(o.descartadas > 0 for o in obs) is a.desborde
    if a.desborde:
        primero = min(o.t_primer_desborde for o in obs)
        assert primero / 1e4 == pytest.approx(a.t_desborde_ms, rel=0.02)
    else:
        assert max(o.cola_max for o in obs) <= a.cota_cola


def test_unidades():
    assert U == 10
