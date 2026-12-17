#!/usr/bin/env python3
"""Traduce los modelos UPPAAL de verificacion/uppaal/ al formato de TChecker,
verifica la alcanzabilidad de los estados de error con tck-reach y guarda
las trazas de los contraejemplos.

Unidad de tiempo: 0.1 us, las mismas constantes que generar_y_verificar.py.

TChecker no tiene cronometros (UPPAAL usa w' == 0 para suspender la tarea de
control mientras corre la ISR). La suspension se representa con un contador k
de ISR atendidas durante el paso y el presupuesto de la tarea se corre en
k veces la duracion de la ISR. Hay dos variantes:
  sobre: la ISR dura entre C_ENC_MIN y C_ENC y el presupuesto se corre entre
         k*C_ENC_MIN y k*C_ENC. Contiene todos los comportamientos del modelo
         con cronometro: si el error no es alcanzable aqui, tampoco alla.
  bajo:  la ISR dura exactamente C_ENC y el presupuesto se corre k*C_ENC.
         Es un subconjunto exacto de esos comportamientos: si el error es
         alcanzable aqui, tambien lo es alla.

Uso: python3 generar.py [--tck ruta/a/tck-reach] [--rapido]
"""
import argparse
import pathlib
import re
import subprocess
import sys

AQUI = pathlib.Path(__file__).resolve().parent
MODELOS = AQUI / "modelos"
TRAZAS = AQUI / "trazas"
U = 10
SUPUESTOS = dict(TS=30 * U, C_CTRL=11 * U, C_CTRL_MIN=2 * U, J=1 * U, C_ENC=3 * U, C_ENC_MIN=1 * U)
F_TESIS = 4591.4
F_PEOR = 1024 * 6000 / 60  # cota: maximo que mide el codificador (tabla 16), no lo que da la planta
KMAX = 64          # tope del contador de ISR por paso; si se alcanza se marca 'saturado'
PCNT_LIM = 32767   # contador de 16 bits con signo del PCNT


def de_cuad(f):
    return max(1, int(1e7 / (4 * f)))


def ha_tesis(f):
    return max(1, int(1e7 / (2 * f)))


def nucleo1(modo, f, variante="sobre", r_lim=None, **cambios):
    """modo: 'tesis' (muestreo de A, sin ISR), 'isr' (cuadratura con ISR por
    flanco) o 'pcnt' (cuadratura con el contador de pulsos del ESP32)."""
    p = dict(SUPUESTOS, DE=de_cuad(f), HA=ha_tesis(f))
    p.update(cambios)
    TS, C, CMIN, J, CE, CEMIN = (p[k] for k in ("TS", "C_CTRL", "C_CTRL_MIN", "J", "C_ENC", "C_ENC_MIN"))
    ce_lo = CEMIN if variante == "sobre" else CE
    L = []
    a = L.append
    a("system:nucleo1")
    a(f"# modo={modo} variante={variante} " + " ".join(f"{k}={v}" for k, v in p.items()))
    for e in ("tau", "liberar", "flanco", "susp", "fin", "fin_tarde"):
        a(f"event:{e}")
    for v in ("trabajo", "vencido", "perdido", "enIsr", "saturado", "tarde"):
        a(f"int:1:0:1:0:{v}")
    a("int:1:0:2:0:cambios")
    a(f"int:1:0:{KMAX}:0:k")
    a(f"int:1:0:{PCNT_LIM}:0:cnt")
    for c in ("t", "w", "r", "y", "x"):
        a(f"clock:1:{c}")
    # Reloj: libera un paso cada TS
    a("process:Reloj")
    a(f"location:Reloj:Periodo{{initial: : invariant: t<={TS}}}")
    a(f"edge:Reloj:Periodo:Periodo:liberar{{provided: t=={TS} : do: if trabajo==1 then vencido=1 end; trabajo=1; t=0}}")
    # Control
    a("process:Control")
    a("location:Control:Espera{initial:}")
    a(f"location:Control:Ejecuta0{{invariant: w<={J}+k*{CE}}}")       # antes de muestrear
    a(f"location:Control:Ejecuta1{{invariant: w<={C + J}+k*{CE}}}")   # ya muestreo
    a("location:Control:Suspendida0")
    a("location:Control:Suspendida1")
    a("location:Control:Retrasada")  # liberado mientras corre una ISR
    a("location:Control:Liberada{committed:}")  # TChecker no admite guardas en sincronizacion debil
    a("edge:Control:Espera:Liberada:liberar{do: r=0; k=0}")
    a("edge:Control:Liberada:Ejecuta0:tau{provided: enIsr==0 : do: w=0}")
    a("edge:Control:Liberada:Retrasada:tau{provided: enIsr==1}")
    a("edge:Control:Retrasada:Ejecuta0:fin{do: w=0}")
    muestra = []
    if modo == "tesis":
        muestra.append("if cambios>=2 then perdido=1 end; cambios=0")
    if modo == "pcnt":
        muestra.append("cnt=0")
    a("edge:Control:Ejecuta0:Ejecuta1:tau{" + (("do: " + "; ".join(muestra)) if muestra else "") + "}")
    fin_ok = f"w>={CMIN}+k*{ce_lo}"
    if r_lim is None:
        a(f"edge:Control:Ejecuta1:Espera:tau{{provided: {fin_ok} : do: trabajo=0}}")
    else:
        a(f"edge:Control:Ejecuta1:Espera:tau{{provided: {fin_ok} && r<={r_lim} : do: trabajo=0}}")
        a(f"edge:Control:Ejecuta1:Espera:tau{{provided: {fin_ok} && r>{r_lim} : do: trabajo=0; tarde=1}}")
    inc = f"if k<{KMAX} then k=k+1 else saturado=1 end"
    a(f"edge:Control:Ejecuta0:Suspendida0:susp{{do: {inc}}}")
    a(f"edge:Control:Ejecuta1:Suspendida1:susp{{do: {inc}}}")
    a("edge:Control:Suspendida0:Ejecuta0:fin")
    a("edge:Control:Suspendida1:Ejecuta1:fin")
    # ISR del codificador (solo actua en modo isr)
    a("process:Isr")
    a("location:Isr:Libre{initial:}")
    a(f"location:Isr:Corre{{invariant: y<={CE}}}")
    a("edge:Isr:Libre:Corre:flanco{do: y=0; enIsr=1}")
    a("edge:Isr:Corre:Corre:flanco{do: perdido=1}")  # llega un flanco con otro pendiente
    a(f"edge:Isr:Corre:Libre:fin{{provided: y>={ce_lo} : do: enIsr=0}}")
    # Codificador
    a("process:Cod")
    a("location:Cod:Gira{initial:}")
    if modo == "isr":
        a(f"edge:Cod:Gira:Gira:flanco{{provided: x>={p['DE']} : do: x=0}}")
    elif modo == "tesis":
        a(f"edge:Cod:Gira:Gira:tau{{provided: x>={p['HA']} : do: if cambios>=1 then perdido=1 end; "
          "if cambios<2 then cambios=cambios+1 end; x=0}")
    else:  # pcnt: el periferico cuenta en hardware; se pierde si el contador se desborda
        a(f"edge:Cod:Gira:Gira:tau{{provided: x>={p['DE']} : do: if cnt=={PCNT_LIM} then perdido=1 "
          "else cnt=cnt+1 end; x=0}")
    # Observador de errores
    a("process:Obs")
    a("location:Obs:Vigila{initial:}")
    for lab in ("vencido", "perdido", "saturado", "tarde"):
        a(f"location:Obs:E_{lab}{{labels: {lab}}}")
        a(f"edge:Obs:Vigila:E_{lab}:tau{{provided: {lab}==1}}")
    a("sync:Reloj@liberar:Control@liberar?")
    # Se declara siempre: un evento que no aparece en ninguna sync es asincrono
    # y Control podria suspenderse sin ISR.
    a("sync:Cod@flanco:Isr@flanco:Control@susp?")
    a("sync:Isr@fin:Control@fin?")
    return "\n".join(L) + "\n", p


def nucleo0(periodo_ms, baudios, c_ser_us=20):
    P_M = int(periodo_ms * 1000 * U)
    C_SER = int(c_ser_us * U)
    T_LINEA = int(round(42 * 10 / baudios * 1e7))
    DORMIR, CAP = 10000, 64
    p = dict(P_M=P_M, C_SER=C_SER, T_LINEA=T_LINEA, DORMIR=DORMIR, CAP=CAP)
    L = ["system:nucleo0", "# " + " ".join(f"{k}={v}" for k, v in p.items()),
         "event:tau", f"int:1:0:{CAP}:0:cola", "int:1:0:1:0:desborde", "clock:1:p", "clock:1:s",
         "process:Productor",
         f"location:Productor:Periodo{{initial: : invariant: p<={P_M}}}",
         f"edge:Productor:Periodo:Periodo:tau{{provided: p=={P_M} : do: p=0; "
         f"if cola=={CAP} then desborde=1 else cola=cola+1 end}}",
         "process:Serie",
         f"location:Serie:Duerme{{initial: : invariant: s<={DORMIR}}}",
         "location:Serie:Revisa{committed:}",
         f"location:Serie:Formatea{{invariant: s<={C_SER}}}",
         f"location:Serie:Transmite{{invariant: s<={T_LINEA}}}",
         f"edge:Serie:Duerme:Revisa:tau{{provided: s=={DORMIR}}}",
         "edge:Serie:Revisa:Duerme:tau{provided: cola==0 : do: s=0}",
         "edge:Serie:Revisa:Formatea:tau{provided: cola>0 : do: s=0; cola=cola-1}",
         f"edge:Serie:Formatea:Transmite:tau{{provided: s=={C_SER} : do: s=0}}",
         f"edge:Serie:Transmite:Revisa:tau{{provided: s=={T_LINEA}}}",
         "process:Obs", "location:Obs:Vigila{initial:}",
         "location:Obs:E_desborde{labels: desborde}",
         "edge:Obs:Vigila:E_desborde:tau{provided: desborde==1}"]
    return "\n".join(L) + "\n", p


def tck(binario, ruta, etiqueta, traza=None):
    cmd = [binario, "-a", "covreach", "-s", "bfs", "-l", etiqueta]
    if traza:
        cmd += ["-C", "concrete", "-o", str(traza)]
    r = subprocess.run(cmd + [str(ruta)], capture_output=True, text=True, timeout=1800)
    out = r.stdout + r.stderr
    m = re.search(r"REACHABLE (true|false)", out)
    if not m:
        raise RuntimeError(f"tck-reach fallo en {ruta}:\n{out}")
    estados = re.search(r"VISITED_STATES (\d+)", out).group(1)
    return m.group(1) == "true", estados, out


def escribir(nombre, texto):
    ruta = MODELOS / f"{nombre}.tck"
    ruta.write_text(texto)
    return ruta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tck", default=str(pathlib.Path.home() / "herramientas/tchecker/build/src/tck-reach"))
    ap.add_argument("--rapido", action="store_true", help="sin busqueda del peor tiempo de respuesta")
    args = ap.parse_args()
    MODELOS.mkdir(exist_ok=True)
    TRAZAS.mkdir(exist_ok=True)
    for f in TRAZAS.glob("*"):
        f.unlink()

    n1 = [
        ("n1_tesis_4591Hz", "tesis", F_TESIS, ["sobre"]),
        ("n1_tesis_102kHz", "tesis", F_PEOR, ["sobre"]),
        ("n1_isr_4591Hz", "isr", F_TESIS, ["sobre", "bajo"]),
        ("n1_isr_102kHz", "isr", F_PEOR, ["sobre", "bajo"]),
        ("n1_pcnt_4591Hz", "pcnt", F_TESIS, ["sobre"]),
        ("n1_pcnt_102kHz", "pcnt", F_PEOR, ["sobre"]),
    ]
    filas = []
    print("# TChecker tck-reach, unidad 0.1 us; supuestos " +
          ", ".join(f"{k}={v}" for k, v in SUPUESTOS.items()))
    for nombre, modo, f, variantes in n1:
        for var in variantes:
            nom = f"{nombre}_{var}" if modo == "isr" else nombre
            texto, p = nucleo1(modo, f, var)
            ruta = escribir(nom, texto)
            fila = [nom]
            for lab in ("vencido", "perdido", "saturado"):
                alc, est, _ = tck(args.tck, ruta, lab)
                if alc and lab != "saturado":  # saturado es un aviso del modelo, no un error
                    tck(args.tck, ruta, lab, TRAZAS / f"{nom}_{lab}.dot")
                fila.append(f"{lab}={'ALCANZABLE' if alc else 'no'} ({est} estados)")
            print(" | ".join(fila), flush=True)
            filas.append(fila)

    n0 = [("n0_10ms_115200", 10, 115200), ("n0_1ms_115200", 1, 115200), ("n0_1ms_921600", 1, 921600)]
    for nom, per, bd in n0:
        texto, p = nucleo0(per, bd)
        ruta = escribir(nom, texto)
        alc, est, _ = tck(args.tck, ruta, "desborde")
        if alc:
            tck(args.tck, ruta, "desborde", TRAZAS / f"{nom}_desborde.dot")
        print(f"{nom} | desborde={'ALCANZABLE' if alc else 'no'} ({est} estados)", flush=True)

    print("\n# Pruebas de cordura (tiempo de ejecucion exagerado)")
    texto, _ = nucleo1("tesis", F_TESIS, "sobre", C_CTRL=400)
    ruta = escribir("cordura_n1_tesis_CCTRL40us", texto)
    alc, est, _ = tck(args.tck, ruta, "vencido", TRAZAS / "cordura_n1_tesis_CCTRL40us_vencido.dot")
    print(f"cordura_n1_tesis_CCTRL40us (C_CTRL=40 us > TS) | vencido={'ALCANZABLE' if alc else 'no'} ({est} estados)")
    texto, _ = nucleo1("isr", F_TESIS, "bajo", C_ENC=600, C_ENC_MIN=600)
    ruta = escribir("cordura_n1_isr_4591Hz_CENC60us", texto)
    alc, est, _ = tck(args.tck, ruta, "perdido", TRAZAS / "cordura_n1_isr_4591Hz_CENC60us_perdido.dot")
    print(f"cordura_n1_isr_4591Hz_CENC60us (C_ENC=60 us > DE) | perdido={'ALCANZABLE' if alc else 'no'} ({est} estados)")
    texto, _ = nucleo0(10, 115200, c_ser_us=7000)
    ruta = escribir("cordura_n0_10ms_CSER7ms", texto)
    alc, est, _ = tck(args.tck, ruta, "desborde", TRAZAS / "cordura_n0_10ms_CSER7ms_desborde.dot")
    print(f"cordura_n0_10ms_CSER7ms (C_SER=7 ms) | desborde={'ALCANZABLE' if alc else 'no'} ({est} estados)")

    if args.rapido:
        return
    print("\n# Peor tiempo de respuesta del paso de control (0.1 us), por biseccion sobre 'tarde'")
    print("# R = menor cota tal que r > R no es alcanzable al terminar el paso")
    for nombre, modo, f, var in [("tesis 4591 Hz", "tesis", F_TESIS, "sobre"),
                                 ("isr 4591 Hz, sobre", "isr", F_TESIS, "sobre"),
                                 ("isr 4591 Hz, bajo", "isr", F_TESIS, "bajo"),
                                 ("pcnt 102.4 kHz", "pcnt", F_PEOR, "sobre")]:
        lo, hi = 0, 3000
        while lo < hi:
            mid = (lo + hi) // 2
            texto, _ = nucleo1(modo, f, var, r_lim=mid)
            alc, _, _ = tck(args.tck, escribir("bis", texto), "tarde")
            if alc:
                lo = mid + 1
            else:
                hi = mid
        print(f"{nombre}: R = {lo}")
    print("\n# Mayor C_CTRL sin vencer el plazo (0.1 us), por biseccion sobre 'vencido'")
    for nombre, modo, f, var in [("tesis 4591 Hz", "tesis", F_TESIS, "sobre"),
                                 ("isr 4591 Hz, sobre", "isr", F_TESIS, "sobre"),
                                 ("isr 4591 Hz, bajo", "isr", F_TESIS, "bajo")]:
        lo, hi = 20, 600
        while lo < hi:
            mid = (lo + hi + 1) // 2
            texto, _ = nucleo1(modo, f, var, C_CTRL=mid)
            alc, _, _ = tck(args.tck, escribir("bis", texto), "vencido")
            if alc:
                hi = mid - 1
            else:
                lo = mid
        print(f"{nombre}: C_CTRL max = {lo}")
    (MODELOS / "bis.tck").unlink(missing_ok=True)


if __name__ == "__main__":
    main()
