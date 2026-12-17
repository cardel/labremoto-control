#!/usr/bin/env python3
"""Genera los modelos UPPAAL de cada escenario, corre verifyta y deja la
salida en salida-verifyta.txt. Tambien busca, por biseccion, los limites
de cada supuesto (peor tiempo de control y de ISR, frecuencia maxima).

Unidad de tiempo de los modelos: 0.1 us.
Uso: python3 generar_y_verificar.py [--verifyta /opt/uppaal/bin/verifyta]

Si verifyta no corre (por ejemplo, sin licencia vigente), el guion lo deja
escrito y calcula las mismas propiedades por analisis de tiempo de respuesta
(seccion analitico()), marcadas como tales. Ese calculo no reemplaza la
verificacion: es la cota que el modelo deberia confirmar.
"""

import argparse
import math
import pathlib
import re
import subprocess

AQUI = pathlib.Path(__file__).resolve().parent
MODELOS = AQUI / "modelos"
U = 10  # unidades por microsegundo

# Supuestos de tiempo de ejecucion en el ESP32 a 240 MHz (ver README).
SUPUESTOS = dict(
    TS=30 * U,  # periodo del lazo, tesis tabla 10
    C_CTRL=11 * U,  # paso de control completo, servo o motor simulado incluido
    C_CTRL_MIN=2 * U,
    J=1 * U,  # deteccion del periodo en la espera activa
    C_ENC=3 * U,  # ISR de flancos con la entrada y salida de interrupcion
    C_ENC_MIN=1 * U,
)
F_TESIS = 4591.4  # Hz, maximo medido en la tabla 4
F_PEOR = 1024 * 6000 / 60  # Hz, 1024 pulsos por vuelta (modelo CB-1024) a 6000 rpm


def de_cuad(f):  # separacion entre flancos de A o B, cuadratura x4
    return max(1, int(1e7 / (4 * f)))


def ha_tesis(f):  # semiperiodo de A
    return max(1, int(1e7 / (2 * f)))


def nucleo1(nombre, cuad, f, **cambios):
    p = dict(
        SUPUESTOS, CUAD="true" if cuad else "false", DE=de_cuad(f), HA=ha_tesis(f), ESCENARIO=nombre
    )
    p.update(cambios)
    return "plantilla_nucleo1.xml", p


def nucleo0(nombre, periodo_ms, baudios, c_ser_us=20):
    t_linea = round(42 * 10 / baudios * 1e7)
    return "plantilla_nucleo0.xml", dict(
        P_M=int(periodo_ms * 1000 * U), C_SER=c_ser_us * U, T_LINEA=t_linea, ESCENARIO=nombre
    )


def generar(nombre, plantilla, p):
    s = (AQUI / plantilla).read_text()
    for k, v in p.items():
        s = s.replace(f"@{k}@", str(v))
    assert "@" not in re.sub(r"<!--.*?-->", "", s.split("<declaration>")[1]), nombre
    ruta = MODELOS / f"{nombre}.xml"
    ruta.write_text(s)
    return ruta


def verificar(verifyta, ruta):
    r = subprocess.run(
        [verifyta, "-q", "-s", str(ruta)], capture_output=True, text=True, timeout=600
    )
    return r.stdout + r.stderr


def resumen(salida):
    """Lista de (formula, resultado) a partir de la salida de verifyta -q."""
    res = []
    for linea in salida.splitlines():
        if "Formula is satisfied" in linea:
            res.append("SI")
        elif "Formula is NOT satisfied" in linea:
            res.append("NO")
        elif re.search(r"(sup|max).*?:\s*-?\d+", linea, re.I) or re.match(r"\s*\[.*\]", linea):
            res.append(linea.strip())
    return res


def biseccion(verifyta, crear, lo, hi, idx):
    """Mayor valor v en [lo, hi] para el que la consulta idx se cumple."""
    if "NO" in [resumen(verificar(verifyta, crear(lo)))[idx]]:
        return None
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if resumen(verificar(verifyta, crear(mid)))[idx] == "SI":
            lo = mid
        else:
            hi = mid - 1
    return lo


def analitico(p):
    """Cotas de peor caso para un escenario de nucleo 1 (mismas suposiciones
    que el modelo: ISR no expropiable que limpia el pendiente al terminar,
    tarea de control expropiable por la ISR, muestreo en [0, J] tras la
    liberacion)."""
    ts, c, j, ce = p["TS"], p["C_CTRL"], p["J"], p["C_ENC"]
    if p["CUAD"] == "true":
        de = p["DE"]
        perdido = de <= ce  # llega otro flanco mientras el anterior sigue pendiente
        r = c + j
        for _ in range(100):  # iteracion clasica R = C + J + ceil(R/DE) C_ENC
            r2 = c + j + math.ceil(r / de) * ce
            if r2 == r or r2 > 10 * ts:
                break
            r = r2
        r = r2
    else:
        perdido = p["HA"] <= ts + j  # dos cambios de A caben entre dos muestras
        r = c + j
    return dict(vencido=r > ts, perdido=perdido, respuesta=r)


def analitico0(p):
    """Nucleo 0: cada muestra ocupa C_SER + T_LINEA; si eso supera P_M la cola
    crece sin tope y se desborda."""
    por_muestra = p["C_SER"] + p["T_LINEA"]
    return dict(desborde=por_muestra > p["P_M"], por_muestra=por_muestra)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verifyta", default="/opt/uppaal/bin/verifyta")
    args = ap.parse_args()
    MODELOS.mkdir(exist_ok=True)
    v = args.verifyta

    escenarios = [
        ("n1_tesis_4591Hz", *nucleo1("tesis, f = 4591.4 Hz (tabla 4)", False, F_TESIS)),
        ("n1_tesis_102kHz", *nucleo1("tesis, f = 102.4 kHz (1024 ppr a 6000 rpm)", False, F_PEOR)),
        ("n1_cuad_4591Hz", *nucleo1("cuadratura con ISR, f = 4591.4 Hz", True, F_TESIS)),
        ("n1_cuad_102kHz", *nucleo1("cuadratura con ISR, f = 102.4 kHz", True, F_PEOR)),
        ("n0_10ms_115200", *nucleo0("muestras cada 10 ms a 115200 baudios", 10, 115200)),
        ("n0_1ms_115200", *nucleo0("muestras cada 1 ms a 115200 baudios", 1, 115200)),
        ("n0_1ms_921600", *nucleo0("muestras cada 1 ms a 921600 baudios", 1, 921600)),
    ]
    lineas = [
        "# Salida de verifyta (UPPAAL 5.0.0) por escenario",
        "# Unidad de tiempo 0.1 us. Supuestos: "
        + ", ".join(f"{k}={val}" for k, val in SUPUESTOS.items()),
        "",
    ]
    sin_licencia = False
    for nombre, plantilla, p in escenarios:
        ruta = generar(nombre, plantilla, p)
        out = verificar(v, ruta)
        sin_licencia |= "License" in out
        an = analitico(p) if "nucleo1" in plantilla else analitico0(p)
        lineas += [
            f"## {nombre}: {p['ESCENARIO']}",
            "parametros: " + ", ".join(f"{k}={val}" for k, val in p.items() if k != "ESCENARIO"),
            "verifyta: " + out.strip(),
            "analitico (no es verifyta): " + ", ".join(f"{k}={val}" for k, val in an.items()),
            "",
        ]
        print(nombre, resumen(out), an)
    if sin_licencia:
        lineas.append(
            "## verifyta no verifico: la licencia instalada no cubre el verificador. "
            "Limites calculados en forma analitica."
        )
        ts, j, ce = SUPUESTOS["TS"], SUPUESTOS["J"], SUPUESTOS["C_ENC"]
        de = de_cuad(F_TESIS)
        lineas += [
            f"C_CTRL maximo con TESIS: {ts - j} (x0.1 us)",
            f"C_CTRL maximo con CUAD a 4591 Hz: {ts - j - ce} (x0.1 us, una ISR por periodo)",
            f"C_ENC maximo con CUAD a 4591 Hz: {de - 1} (x0.1 us)",
            f"C_ENC maximo con CUAD a 102.4 kHz: {de_cuad(F_PEOR) - 1} (x0.1 us)",
            f"f maxima sin perder flancos con TESIS: {1e7 / (2 * (ts + j + 1)):.0f} Hz "
            f"(semiperiodo de A mayor que Ts + J)",
        ]
        (AQUI / "salida-verifyta.txt").write_text("\n".join(lineas) + "\n")
        print("\n".join(lineas[-6:]))
        return

    # Limites de los supuestos (biseccion sobre la consulta indicada).
    lineas.append("## Limites por biseccion")
    lims = [
        (
            "C_CTRL maximo con TESIS a 4591 Hz (consulta A[] !vencido)",
            lambda c: generar("bis", *nucleo1("bis", False, F_TESIS, C_CTRL=c)),
            2 * U,
            60 * U,
            0,
        ),
        (
            "C_CTRL maximo con CUAD a 4591 Hz (A[] !vencido)",
            lambda c: generar("bis", *nucleo1("bis", True, F_TESIS, C_CTRL=c)),
            2 * U,
            60 * U,
            0,
        ),
        (
            "C_ENC maximo con CUAD a 4591 Hz (A[] !perdido)",
            lambda c: generar("bis", *nucleo1("bis", True, F_TESIS, C_ENC=c)),
            1 * U,
            100 * U,
            1,
        ),
        (
            "C_ENC maximo con CUAD a 102.4 kHz (A[] !perdido)",
            lambda c: generar("bis", *nucleo1("bis", True, F_PEOR, C_ENC=c, C_ENC_MIN=1)),
            1,
            100,
            1,
        ),
        (
            "HA minimo con TESIS (semiperiodo de A, 0.1 us): se busca el mayor "
            "1e7/(2 HA) en Hz que cumple A[] !perdido",
            None,
            None,
            None,
            None,
        ),
    ]
    for desc, crear, lo, hi, idx in lims:
        if crear is None:
            # frecuencia maxima del metodo de la tesis: biseccion sobre HA
            def crear_ha(ha_neg):
                return generar("bis", *nucleo1("bis", False, F_TESIS, HA=-ha_neg))

            # mayor -HA que cumple = menor HA que cumple
            r = biseccion(v, crear_ha, -2000, -1, 1)
            ha = -r if r is not None else None
            txt = (
                f"{desc}: HA = {ha} -> f max = {1e7 / (2 * ha):.0f} Hz"
                if ha
                else f"{desc}: ninguno"
            )
        else:
            r = biseccion(v, crear, lo, hi, idx)
            txt = f"{desc}: {r} (x0.1 us)" if r is not None else f"{desc}: ninguno en el rango"
        print(txt)
        lineas.append(txt)
    (MODELOS / "bis.xml").unlink(missing_ok=True)
    (AQUI / "salida-verifyta.txt").write_text("\n".join(lineas) + "\n")


if __name__ == "__main__":
    main()
