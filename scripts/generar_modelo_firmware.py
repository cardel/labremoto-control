#!/usr/bin/env python3
"""Genera los encabezados del firmware con los modelos discretos del servo y del motor.

La fuente es web/modelos.json, que exporta el paquete Python
(src/labremoto/exportar.py). El firmware, el WebAssembly de la página y la
simulación de PC leen los coeficientes de estos encabezados, así que los cuatro
usan la misma realización discreta de la ecuación (7) y el mismo motor físico.

Uso: python3 scripts/generar_modelo_firmware.py [--comprobar]
Con --comprobar no escribe: sale con código 1 si algún encabezado del
repositorio no coincide con lo que se generaría.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FUENTE = RAIZ / "web" / "modelos.json"
DESTINO = RAIZ / "firmware" / "lib" / "labcore" / "src" / "modelo_servo_generado.h"
DESTINO_MOTOR = RAIZ / "firmware" / "lib" / "labcore" / "src" / "modelo_motor_generado.h"


def num(x: float) -> str:
    """Literal de C que vuelve al mismo double."""
    return repr(float(x))


def generar(modelos: dict) -> str:
    p = modelos["plantas"]["servo_velocidad"]
    d = p["discreto"]
    c = p["continuo"]
    ts_us = round(d["ts"] * 1e6)
    if abs(ts_us * 1e-6 - d["ts"]) > 1e-15:
        raise ValueError("el periodo no es un número entero de microsegundos")
    n = len(d["B"])
    # A - I se guarda aparte: en float (ESP32) los elementos de la diagonal
    # de A redondean a 1 y se perdería la dinámica lenta.
    ami = [[d["A"][i][j] - (1.0 if i == j else 0.0) for j in range(n)] for i in range(n)]
    filas = ",\n    ".join("{" + ", ".join(num(v) for v in f) + "}" for f in ami)
    sat = modelos["saturacion_entrada"]
    coef, expo = num(modelos["disturbio_coef"]), num(modelos["disturbio_exp"])
    return f"""// GENERADO por scripts/generar_modelo_firmware.py desde web/modelos.json.
// No se edita a mano: se cambia el modelo en src/labremoto y se regenera.
//
// Servo, ecuacion (7) de la tesis, {c["pagina"]}:
//   num = {c["num"]}
//   den = {c["den"]}
// Realizacion equilibrada y discretizada con retencion de orden cero
// (ModeloDiscreto.desde_continuo), Ts = {ts_us} us:
//   x[k+1] = x[k] + (A - I) x[k] + B u[k],  y[k] = C x[k] + D u[k]
#pragma once

namespace lab {{
namespace servo_gen {{

const unsigned kTsUs = {ts_us};
const int kOrden = {n};
const double kAmI[{n}][{n}] = {{
    {filas}}};
const double kB[{n}] = {{{", ".join(num(v) for v in d["B"])}}};
const double kC[{n}] = {{{", ".join(num(v) for v in d["C"])}}};
const double kD = {num(d["D"])};
const double kZonaMuerta = {num(modelos["zona_muerta"])};    // p. 35
const double kSatMin = {num(sat[0])}, kSatMax = {num(sat[1])};  // tabla 4
const double kDistCoef = {coef}, kDistExp = {expo};  // ec. (8)

}}  // namespace servo_gen
}}  // namespace lab
"""


def generar_motor(modelos: dict) -> str:
    p = modelos["plantas"]["motor"]
    d = p["discreto"]
    q = p["parametros"]
    ts_us = round(d["ts"] * 1e6)
    if abs(ts_us * 1e-6 - d["ts"]) > 1e-15:
        raise ValueError("el periodo no es un número entero de microsegundos")
    n = len(d["Bu"])
    ami = [[d["A"][i][j] - (1.0 if i == j else 0.0) for j in range(n)] for i in range(n)]
    filas = ",\n    ".join("{" + ", ".join(num(v) for v in f) + "}" for f in ami)
    params = "\n".join(
        f"const double k{nombre.capitalize()} = {num(valor)};"
        for nombre, valor in q.items()
        if nombre != "retardo"
    )

    def vec(clave: str) -> str:
        return "{" + ", ".join(num(v) for v in d[clave]) + "}"

    return f"""// GENERADO por scripts/generar_modelo_firmware.py desde web/modelos.json.
// No se edita a mano: se cambia el modelo en src/labremoto/motor.py y se regenera.
//
// Motor DC con freno y carga resonante, {p["continuo"]["pagina"]}.
// Estados: corriente [A], velocidad del motor [rad/s], torsion del resorte
// [rad] y velocidad del eje de salida [rad/s]. Retencion de orden cero,
// Ts = {ts_us} us, con el par del freno como segunda entrada:
//   x[k+1] = x[k] + (A - I) x[k] + Bu u[k - nd] + Bf Tf[k],  v[k] = C x[k]
#pragma once

namespace lab {{
namespace motor_gen {{

const unsigned kTsUs = {ts_us};
const double kTs = {num(d["ts"])};
const int kOrden = {n};
const double kAmI[{n}][{n}] = {{
    {filas}}};
const double kBu[{n}] = {vec("Bu")};
const double kBf[{n}] = {vec("Bf")};
const double kC[{n}] = {vec("C")};
const unsigned kRetardoMuestras = {d["retardo_muestras"]};
const unsigned kPulsosReferencia = {p["pulsos_referencia"]};
// Parametros fisicos (SI) para el limite de corriente y el freno.
{params}

}}  // namespace motor_gen
}}  // namespace lab
"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--comprobar", action="store_true")
    args = ap.parse_args()
    modelos = json.loads(FUENTE.read_text(encoding="utf-8"))
    pares = [(DESTINO, generar(modelos)), (DESTINO_MOTOR, generar_motor(modelos))]
    if args.comprobar:
        malos = [
            d
            for d, texto in pares
            if (d.read_text(encoding="utf-8") if d.exists() else "") != texto
        ]
        for d in malos:
            print(f"{d.relative_to(RAIZ)} no coincide con web/modelos.json", file=sys.stderr)
        if malos:
            return 1
        print("encabezados al día")
        return 0
    for destino, texto in pares:
        destino.write_text(texto, encoding="utf-8")
        print(f"escrito {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
