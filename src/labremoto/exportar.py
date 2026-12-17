"""Exporta los coeficientes discretos y una tabla de referencia para el laboratorio web."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import modelos, motor
from .pid import PIDDiscreto
from .planta import crear_planta
from .simulacion import lazo_cerrado

# Ganancias y escenarios por defecto del laboratorio web. Las del servo en
# velocidad y las del motor salen de la tesis (p. 82); las de la posición y el
# filtro se escogieron aquí con margen de ganancia mayor que 2 sobre el modelo lineal.
# El freno por defecto es 3. Con 6 la velocidad máxima de la ec. (8) es 0.94 V, menos
# que la referencia de 1 V, y la integral del PI crece sin tope; con 3 es 2.05 V y el
# lazo la alcanza. La tesis no midió la respuesta en el tiempo con el freno.
ESCENARIOS = {
    "servo_velocidad": {
        "titulo": "Servo: velocidad",
        "unidad_salida": "V (escala de velocidad)",
        "pid": {"kp": 0.03, "ki": 0.25, "kd": 0.0, "tf": 0.0},
        "referencia": 1.0,
        "duracion": 10.0,
        "t_escalon": 0.0,
        "disturbio": [5.0, 3.0],
        "continuo": modelos.servo_velocidad,
    },
    "servo_posicion": {
        "titulo": "Servo: posición",
        "unidad_salida": "V·s (integral de la velocidad)",
        "pid": {"kp": 0.2, "ki": 0.0, "kd": 0.0, "tf": 0.0},
        "referencia": 5.0,
        "duracion": 15.0,
        "t_escalon": 0.0,
        "disturbio": [1.0, 3.0],
        "continuo": modelos.servo_posicion,
    },
    "motor": {
        "titulo": "Motor DC con freno (modelo físico)",
        "unidad_salida": "V (escala de velocidad)",
        "pid": {"kp": 0.03, "ki": 0.25, "kd": 0.0, "tf": 0.0},
        "referencia": 1.0,
        "duracion": 10.0,
        "t_escalon": 0.0,
        "disturbio": [5.0, 3.0],
        "continuo": motor.funcion_transferencia,
    },
    "filtro": {
        "titulo": "Filtro Butterworth de cuarto orden",
        "unidad_salida": "V",
        "pid": {"kp": 0.2, "ki": 3000.0, "kd": 0.0, "tf": 0.0},
        "referencia": 1.0,
        "duracion": 0.005,
        "t_escalon": 0.0,
        "disturbio": None,
        "continuo": modelos.filtro_componentes,
    },
}

FILAS_TABLA = 500
"""Filas aproximadas por corrida en la tabla de referencia."""


def paso_tabla(duracion: float, ts: float) -> int:
    """Cada cuántas muestras se guarda una fila; sim.js usa la misma regla."""
    return max(1, int(duracion / ts / FILAS_TABLA))


def _pid(nombre: str, ts: float) -> PIDDiscreto:
    g = ESCENARIOS[nombre]["pid"]
    return PIDDiscreto(g["kp"], g["ki"], g["kd"], ts=ts, tf=g["tf"])


def corrida_referencia(
    nombre: str, ts: float = modelos.PERIODO_MUESTREO_S, con_disturbio: bool = False
):
    """Corrida en lazo cerrado del escenario por defecto de una planta."""
    esc = ESCENARIOS[nombre]
    dist = tuple(esc["disturbio"]) if con_disturbio and esc["disturbio"] else None
    return lazo_cerrado(
        crear_planta(nombre, ts),
        _pid(nombre, ts),
        esc["referencia"],
        esc["duracion"],
        esc["t_escalon"],
        dist,
    )


def modelos_web(ts: float = modelos.PERIODO_MUESTREO_S) -> dict:
    """Diccionario que lee el laboratorio web."""
    plantas = {}
    for nombre, esc in ESCENARIOS.items():
        planta = crear_planta(nombre, ts)
        cont = esc["continuo"]()
        continuo = {"num": list(cont.num), "den": list(cont.den), "pagina": cont.pagina}
        if nombre == "motor":
            continuo["retardo"] = planta.parametros.retardo
        plantas[nombre] = {
            "titulo": esc["titulo"],
            "unidad_salida": esc["unidad_salida"],
            "discreto": planta.modelo.como_dict(),
            "continuo": continuo,
            "no_linealidad_servo": nombre.startswith("servo") or nombre == "motor",
            "integrar": nombre == "servo_posicion",
            "limite_salida": list(modelos.RANGO_DAQ_V) if nombre == "filtro" else None,
            "admite_disturbio": esc["disturbio"] is not None,
            "pid": esc["pid"],
            "referencia": esc["referencia"],
            "duracion": esc["duracion"],
            "t_escalon": esc["t_escalon"],
            "disturbio": esc["disturbio"],
        }
        if nombre == "motor":
            plantas[nombre]["tipo"] = "motor"
            plantas[nombre]["parametros"] = planta.parametros.como_dict()
            plantas[nombre]["pulsos_referencia"] = motor.PULSOS_REFERENCIA
    return {
        "ts": ts,
        "zona_muerta": modelos.ZONA_MUERTA_V,
        "saturacion_entrada": list(modelos.SATURACION_ENTRADA_V),
        "rango_daq": list(modelos.RANGO_DAQ_V),
        "disturbio_coef": 7.09,
        "disturbio_exp": -1.13,
        "plantas": plantas,
    }


def tabla_referencia(ts: float = modelos.PERIODO_MUESTREO_S) -> dict:
    """Muestras de las corridas por defecto (con y sin freno) para comparar con JS.

    Además de las filas guarda la suma de y y de u sobre todas las muestras, que
    resume la corrida completa y no solo las filas guardadas.
    """
    tabla = {"ts": ts, "corridas": {}}
    for nombre, esc in ESCENARIOS.items():
        variantes = [False, True] if esc["disturbio"] else [False]
        for con in variantes:
            c = corrida_referencia(nombre, ts, con)
            paso = paso_tabla(esc["duracion"], ts)
            clave = nombre + ("+disturbio" if con else "")
            tabla["corridas"][clave] = {
                "paso": paso,
                "n": len(c.t),
                "suma_y": float(np.sum(c.y)),
                "suma_u": float(np.sum(c.u)),
                "t": c.t[::paso].tolist(),
                "y": c.y[::paso].tolist(),
                "u": c.u[::paso].tolist(),
            }
    return tabla


def bode_referencia(nombre: str, w: np.ndarray) -> dict:
    """Magnitud (dB) y fase (grados, sin desenrollar) del lazo abierto con el PID por defecto."""
    esc = ESCENARIOS[nombre]
    g = esc["pid"]
    s = 1j * w
    c = g["kp"] + g["ki"] / s + g["kd"] * s / (g["tf"] * s + 1)
    cont = esc["continuo"]()
    lazo = c * np.polyval(cont.num, s) / np.polyval(cont.den, s)
    if nombre == "motor":
        lazo = lazo * np.exp(-s * motor.parametros_ajustados().retardo)
    return {
        "w": w.tolist(),
        "mag_db": (20 * np.log10(np.abs(lazo))).tolist(),
        "fase": np.degrees(np.angle(lazo)).tolist(),
    }


def escribir(directorio: Path) -> list[Path]:
    """Escribe modelos.json, referencia.json y modelos.js, que abre la página sin servidor."""
    directorio.mkdir(parents=True, exist_ok=True)
    datos = modelos_web()
    texto = json.dumps(datos, indent=1)
    rutas = [directorio / "modelos.json", directorio / "modelos.js", directorio / "referencia.json"]
    rutas[0].write_text(texto + "\n", encoding="utf-8")
    rutas[1].write_text("window.MODELOS = " + texto + ";\n", encoding="utf-8")
    rutas[2].write_text(json.dumps(tabla_referencia()) + "\n", encoding="utf-8")
    return rutas


def main() -> None:
    """Escribe los archivos en web/."""
    for ruta in escribir(Path("web")):
        print(ruta)
