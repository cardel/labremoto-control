# La actualización de 2026

En diciembre de 2026 el proyecto se retomó con tres metas: pasar los modelos de
la tesis a Python con pruebas que reproduzcan sus tablas y figuras, ofrecer el
laboratorio virtual en el navegador y rediseñar el laboratorio remoto con el
lazo de control en un microcontrolador. El código de 2010 no se conserva, así
que todo se escribió de nuevo a partir del documento.

## Por qué cambió la arquitectura

La pila de 2010 dependía de piezas que hoy no se consiguen o no se mantienen:
RTAI 3.7.1 sobre Ubuntu 9.04 con un núcleo compilado a mano, ScicosLab 4.3,
QRtaiLAB portado a Windows, applets de Java, PHP 4 y una tarjeta NI-PCI 6229 en
un servidor Dell de 2006. La tesis misma pedía en su trabajo futuro una
aplicación para simular sin estar conectado al laboratorio y un acceso desde
fuera de la universidad (p. 87 y 88). Una página estática que corre la
simulación en el navegador cubre la primera petición, y se puede publicar en
GitHub Pages.

| Pieza | 2010 | 2026 |
|---|---|---|
| Lazo de control a 30 µs | Scicos compilado como proceso de RTAI en un servidor | ESP32: tarea de control en un núcleo, interrupción del codificador y tarea serie en el otro ([`main_esp32.cpp`](../../firmware/src/main_esp32.cpp)) |
| Entrada y salida | NI-PCI 6229 con COMEDI | DAC y GPIO del ESP32 |
| Medición de velocidad | bloques `toto` y `coto` del anexo B | [`decodificador_tesis.h`](../../firmware/lib/labcore/src/decodificador_tesis.h), igual bit a bit, más un decodificador en cuadratura |
| Modelos | IDENT de MATLAB y Scilab | Python con python-control y SciPy ([`src/labremoto/`](../../src/labremoto/)) |
| Laboratorio virtual | emulación en RTAI y simulación en XMLLab | página web con el firmware compilado a WebAssembly ([`web/`](../../web/)) |
| Cliente del estudiante | QRtaiLAB, con Wine en Linux | navegador; el ESP32 habla un protocolo de texto por el puerto serie |
| Tiempo real | pruebas `latency`, `switches` y `preempt` de RTAI | análisis de tiempo de respuesta, simulación de la planificación y TChecker ([`verificacion/`](../../verificacion/)) |

## Modelos en Python

[`modelos.py`](../../src/labremoto/modelos.py) contiene la ec. (7), la ec. (10),
el filtro armado con los componentes de la figura 32 y las no linealidades de la
tabla 4 y de la ec. (8), cada constante con su página.
[`datos_tesis.py`](../../src/labremoto/datos_tesis.py) transcribe las tablas 4 a 7
y las lecturas de las figuras. Las pruebas de [`tests/`](../../tests/) comparan
los modelos con esas tablas. Donde el modelo y la tesis no coinciden, la prueba
queda como `xfail` estricta con la causa probable y ninguna tolerancia se movió
para que una prueba pasara. [`scripts/figuras_tesis.py`](../../scripts/figuras_tesis.py)
regenera las figuras de [`figuras/`](../../figuras/).

## La página web

[`web/index.html`](../../web/index.html) abre desde el disco, sin servidor, y
tiene tres pestañas.

- **Servo.** Corre el lazo del firmware (decodificador, PID y modelo del servo),
  compilado con Emscripten a WebAssembly. El estudiante elige lazo de velocidad o
  posición, el método de medición (el contador de la tesis, cuadratura o ideal),
  las ganancias y el freno. Las pruebas comparan el WebAssembly con el mismo
  código compilado para el PC, muestra a muestra.
- **Filtro.** Muestra el Bode del filtro de la figura 32 y su respuesta a una
  senoidal, y debajo el circuito armado en CircuitJS, el simulador de circuitos
  de falstad.com, cargado en un marco. Sin conexión, la página oculta el marco.
- **Microcontrolador.** Ejecuta el firmware compilado para un Arduino Uno en
  AVR8js, un emulador del AVR en JavaScript, con la placa de
  `@wokwi/elements`. El Uno cierra el lazo cada 1 ms con decodificación en
  cuadratura y una salida PWM filtrada, contra el modelo del servo que corre en
  la página.

El Uno no alcanza los 30 µs de la tesis; corre a 1 ms, y el método de la tesis,
que muestrea el canal A en cada periodo, perdería flancos a esa tasa. Por eso usa
cuadratura.

## El motor con freno

La ec. (7) describe el servo como una caja negra. Para mostrar en la página la
corriente de armadura y el efecto físico del freno, el repositorio agrega un
modelo de cuatro estados en [`motor.py`](../../src/labremoto/motor.py): corriente
de armadura, velocidad del motor, torsión del resorte de la carga y velocidad del
eje de salida. El freno es un par viscoso en el eje del motor, calibrado para que
la velocidad final con la entrada saturada siga la ec. (8), con el límite de 2 A
de la tabla 15. El modelo supone el codificador en el eje de salida.

La ec. (7) tiene un cero en +13,39 rad/s, en el semiplano derecho, que un motor
de corriente directa con carga elástica no produce. Un ajuste sin nada que lo
reemplace queda lejos, con un error RMS de 0,2006 V frente al escalón de la ec.
(7). El repositorio lo trata como un retardo puro a la entrada: el ajuste por
mínimos cuadrados da 86 ms (2862 periodos de 30 µs) y un RMS de 0,0370 V, con
R² de 0,99921. La medida de la figura 27 arranca unos 0,2 s después del escalón,
leída a ojo, sin la caída inicial que dibuja la ec. (7). Un retardo no cambia la
magnitud de la respuesta en frecuencia y el cero sí, de modo que el modelo con
retardo falla en dos filas de la tabla 5 (2,1 Hz y 3 Hz). `motor.py` ofrece
también la variante con el factor $(1 - s/13.39)$ en cascada, que recupera esa
magnitud a cambio de una parte no física. El retardo es opcional en todas las
implementaciones.

Kt, R y L son supuestos, porque la tabla 15 no es coherente (ver abajo). Solo
reescalan inercias y resorte: con R de 4 a 16 Ω y Kt de 0,02 a 0,06 el ajuste da
el mismo RMS. Con el freno puesto, la carga oscila contra el resorte sin
amortiguamiento, y la tesis no tiene datos en el tiempo con freno para
contrastarlo. Las figuras son [`motor_ajuste.png`](../../figuras/motor_ajuste.png)
y [`motor_freno.png`](../../figuras/motor_freno.png).

## Verificación temporal

La tesis comprobó el tiempo real con las pruebas de RTAI. En el ESP32 la
pregunta es otra: si el paso de control termina antes de 30 µs mientras la
interrupción del codificador lo interrumpe, y si se pierden flancos. El
repositorio la responde de tres formas en [`verificacion/`](../../verificacion/):
un análisis de tiempo de respuesta con prioridades fijas (Joseph y Pandya, 1986;
Audsley et al., 1993) en `rta.py`, una simulación de eventos discretos de los dos
núcleos y modelos de autómatas temporizados verificados con TChecker. Los tres
dan los mismos veredictos.

| Escenario | Plazo de 30 µs | Flancos |
|---|---|---|
| Método de la tesis, 4591,4 Hz (máximo de la tabla 4) | cumple | sin pérdida |
| Método de la tesis, 102,4 kHz | cumple | se pierden |
| Interrupción por flanco, 4591,4 Hz | cumple | sin pérdida |
| Interrupción por flanco, 102,4 kHz | se vence | se pierden |
| Contador de pulsos PCNT del ESP32, las dos frecuencias | cumple | sin pérdida |

102,4 kHz es el canal A de un codificador de 1024 pulsos a 6000 rpm, el máximo
de la tabla 16, y no una velocidad que alcance la planta. En el enlace serie, una
muestra cada 10 ms cabe a 115 200 baudios y una cada 1 ms necesita 921 600.
Todos los tiempos de ejecución (11 µs por paso de control, 3 µs por
interrupción) son supuestos hasta medirlos en el chip con la orden `TIEMPOS?`.
Los modelos para UPPAAL están escritos pero no se han verificado, porque la
licencia instalada no cubre el verificador.

## Lo que queda por probar con hardware

El firmware del ESP32 compila y sus pruebas pasan en el PC, pero no ha corrido
en el chip. Quedan por medir los tiempos de ejecución, por confirmar los pulsos
por vuelta del codificador y el eje en que va, y por decidir entre el DAC de 8
bits del ESP32 (78 mV por código, cerca de la zona muerta de 0,1 V) y un
MCP4922 de 12 bits. La lista completa está en el
[README del firmware](../../firmware/README.md).

## Erratas y discrepancias de la tesis

Rehacer los modelos obligó a contrastar cada cifra con la página. Estas son las
diferencias encontradas, con la página impresa y cómo las trata el repositorio.

| Página | Qué dice la tesis | Qué se encontró | Cómo se resolvió |
|---|---|---|---|
| p. 37, ec. (7) | $6.027\times10^{-15}\,s^2 - 68.42\,s + 916.1$ | El texto extraído del PDF pierde el signo menos y el exponente negativo; una extracción automática leyó $10^{15}$ y el primer firmware usó $+68.42$ | Se leyó la imagen de la página. El código usa $-68.42$ y $10^{-15}$, y una prueba falla si el término en $s$ del firmware no es negativo |
| p. 37, ec. (7) | Modelo de IDENT con dos ceros | El cero en +13,39 rad/s no corresponde a la física del motor; el de $s^2$ está cerca de 1,1 × 10¹⁶ rad/s | El motor físico usa un retardo de 86 ms o el factor $(1 - s/13.39)$, a elección |
| p. 42, ec. (10) | Modelo del filtro | Tiene cuatro polos reales (644, 874, 1609 y 2065 Hz), no es un Butterworth y vale 0,64 en 500 Hz, donde la tabla 7 da 0,99. Solo el coeficiente de $s^3$, normalizado, coincide con el de los componentes | El código usa los componentes de la figura 32; `filtro_ec10()` conserva la ecuación impresa y su prueba es `xfail` |
| p. 38, tabla 5 | Columna en rad/s | Los valores están en Hz: el máximo de 11 V en 1 coincide con la resonancia de la ec. (7) en 1,01 Hz | Se lee en Hz |
| p. 83, figuras 72 y 73 | Emulación y simulación del mismo modelo con el mismo PI, descritas como similares | No concuerdan: la 72 tiene su primer máximo de 0,85 en 0,9 s; la 73, de 1,02 en 1,1 s, y su máximo de 1,06 en 2,1 s es el segundo. La tesis no dice qué modelo simuló XMLLab | Las lecturas de la figura 73 quedan en dos pruebas `xfail`: ni el modelo lineal ni el que tiene zona muerta la reproducen |
| p. 43, tabla 7 | Respuesta del filtro hasta 5 kHz | Entre 3,0 y 3,3 kHz cae de 0,5 a 0,11, unos 300 dB por década, que ningún filtro lineal de orden 4 da; de 2 a 2,7 kHz queda por encima del Butterworth; desde 3,3 kHz se queda en 0,1 | Error de medición o de transcripción probable en 3 kHz y piso de medición desde 3,3 kHz; prueba `xfail` |
| p. 96, anexo B | Bloque `toto` | El comentario de cabecera cierra con `/*` en lugar de `*/`, y el bloque impreso no compila. Sus comentarios hablan de una referencia de 1 Hz y el texto de 100 Hz | `toto_impreso.c` queda como está impreso y `toto.c` corrige ese carácter; se usa 100 Hz |
| p. 94, tabla 15 | Constante de torque de 0,0033 N/m; corrientes máximas de 3 A y de 2 A | La unidad no es la de una constante de torque (N·m/A), y con ese valor el motor giraría en vacío a unos 69 000 rpm con 24 V | Kt = Ke = 0,0382 N·m/A, de 24 V a 6000 rpm; R = 8 Ω, de 24 V entre 3 A; L = 8 mH supuesta; 2 A como límite de armadura |
| p. 31 a 33 | Se escoge el control por campo | Las tablas 2 y 3 se midieron con control por armadura, y el modelo del repositorio está escrito con las ecuaciones de armadura | `matrices_campo()` arma el modelo de control por campo y una prueba comprueba que da el mismo ajuste a la ec. (7); la corriente de la página es una variable del modelo, no una medida del ES151 |
| p. 33 y 94 | Codificador CB-1024LC en el texto, CB-1024L en la tabla 16, resolución "Alta" | No hay pulsos por vuelta ni eje de montaje | Se suponen 1024 pulsos por el nombre y el eje de salida: 4340 Hz con 1024 pulsos son 254 rpm, cerca de los 200 rpm del eje de salida de la tabla 15; el firmware acepta otro número con la orden `PPR` |
| p. 63 | Cuenta máxima de 50 en 10 ms | Con 4591,4 Hz, el máximo de la tabla 4, la cuenta es 45 o 46 | Las pruebas del firmware comprueban 2 o 3 cuentas a 250 Hz y 45 o 46 a 4591,4 Hz |
| p. 79 | Latencia promedio de 20 µs; preempt con máximo de 15 µs y promedio de 5 µs | El registro impreso de `latency` muestra promedios de 76 a 163 ns, y el de `preempt` un `lat max` de 5633 ns y un `jit fast` de 15 701 ns | Solo se documenta; ninguna cifra entra al código |
| p. 94, tabla 17 | NI-PCI 6229 con 2 entradas y 16 salidas analógicas y 8 E/S digitales | Las cifras no corresponden a la tarjeta | La hoja de datos de la serie M de National Instruments da para la PCI-6229 32 entradas y 4 salidas analógicas de 16 bits y 48 E/S digitales; el 16 de la tabla parece ser la resolución. El código nuevo no usa la tarjeta |

Hay además diferencias menores que no afectan los cálculos. La columna negativa
de la tabla 4 lleva el encabezado "Vin > 0" y repite al final la fila de −0,1 V
(el código la omite). El servo se llama ES151 y EST151 según la página. PERI es
"Plataforma de experimentación remota en ingeniería" en el resumen y "de
procesamiento remoto" en la p. 2. Dos anexos se llaman D (p. 102 y 114), y la
numeración del capítulo 4 salta de 4.3.2.4.4 a 4.3.4.4.5.
