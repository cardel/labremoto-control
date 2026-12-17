# Firmware ESP32 del laboratorio remoto de control

Rediseño del lazo de control de la tesis de pregrado de 2010 (servosistema
ES151 con codificador incremental, antes con RTAI, Scicos y la NI-6229). El
lazo corre en un ESP32 con el framework Arduino; Python queda para modelos,
servidor y análisis, y habla con el ESP32 por el puerto serie.

## Estructura

| Ruta | Contenido |
|---|---|
| `lib/labcore/src/` | Lógica portable en C++, sin dependencias del hardware: decodificación del codificador, PID, modelo del servo, protocolo y cola sin bloqueo |
| `src/main_esp32.cpp` | Programa del ESP32: pines, tareas, ISR, DAC |
| `src/main_pc.cpp` | El mismo lazo compilado para el PC (simulación de nivel 1) |
| `test/` | Pruebas Unity en el PC, incluida la equivalencia con el anexo B |
| `legacy/anexo-b/` | Código C de la tesis (bloques `toto` y `coto`) y un `scicos_block4.h` de prueba |
| `herramientas/` | Prueba de punta a punta en Python y medición de tiempos en el PC |
| `herramientas/resultados/` | Salidas de la última corrida |

## Qué hace el lazo

Cada `Ts = 30 us` (periodo de la tesis, tabla 10) la tarea de control:

1. lee los canales A y B del codificador (o los del codificador virtual si la
   planta es simulada);
2. actualiza la medida de velocidad con uno de tres métodos:
   - `TESIS`: el de la sección 4.3.2.4.1. Cuenta flancos de subida de A en
     ventanas de 10 ms (reset de 100 Hz), un flip-flop D con D = A y reloj B
     da el sentido, y la velocidad es la cuenta dividida entre 5 o entre -5.
     Reproduce bit a bit los bloques `toto` y `coto` del anexo B;
   - `CUAD`: decodificación en cuadratura x4 por tabla de transiciones, con
     la misma ventana y la misma escala (cuentas x4 / 4 / 5). Con la planta
     real la llama una ISR en cada flanco de A o B;
   - `IDEAL`: la salida del modelo, sin codificador (solo con planta simulada);
3. en modo `POSICION` integra la velocidad (integrador por software, como en
   la tesis);
4. calcula la acción: lazo abierto (`u = ref`) o PID discreto en forma
   paralela, `u = Kp e + I + Kd (e - e_ant)/Ts` con `I += Ki Ts e`,
   saturado en [-10, 10] V. Antisaturación por integración condicional y
   compensación de zona muerta opcionales (apagadas por defecto, como en la
   tesis);
5. escribe el DAC (planta real) o avanza el modelo del servo un paso (planta
   simulada);
6. cada 10 ms (configurable) deja una muestra `t, ref, y, u` en una cola sin
   bloqueo que vacía la tarea serie.

La escala de velocidad es la de la tesis: 500 Hz del canal A por voltio (50
flancos por ventana de 10 ms son 10 V). Con ella la ganancia en continua del
modelo (916.1/188.9 = 4.85) coincide con la tabla 4, donde 1 V produce
2340.8 Hz, es decir 4.68 V.

### Modelo del servo dentro del ESP32

`G(s) = (6.027e-15 s^2 - 68.42 s + 916.1) / (s^3 + 6.187 s^2 + 50.33 s + 188.9)`
(ecuación 7, p. 37; el signo del término en `s` se leyó en la imagen de la
página). Los coeficientes discretos, con retención de orden cero a 30 us,
salen de `lib/labcore/src/modelo_servo_generado.h`, que
`scripts/generar_modelo_firmware.py` escribe desde `web/modelos.json`; así el
firmware, el WebAssembly de la página y el paquete Python usan la misma
realización, y `tests/test_firmware_modelo.py` falla si el encabezado se
desincroniza. El paso es incremental, `x += (A - I) x + B u`, con suma
compensada cuando el tipo es `float`. La entrada tiene zona muerta de 0.1 V
(p. 35) y saturación en 1.8 V y -1.9 V (tabla 4); si se fija un disturbio x
de hasta 10, la salida queda limitada a `7.09 x^-1.13` (ecuación 8). El
codificador virtual genera A y B a partir de esa velocidad. El modelo solo
vale con `Ts` = 30 us: con otro periodo la planta queda en `REAL`.

### Motor con freno dentro del ESP32

`MODELO MOTOR` cambia la planta simulada por el motor físico de
`src/labremoto/motor.py` (`lib/labcore/src/planta_motor.h`): armadura, rotor,
reductor de 30 a 1, resorte y volante de carga, con cuatro estados. Los
coeficientes salen de `lib/labcore/src/modelo_motor_generado.h`, que el mismo
guion escribe desde `web/modelos.json`. En cada periodo la entrada pasa por la
zona muerta y la saturación, espera en una cola de 2862 periodos (86 ms, el
retardo del ajuste; `RETMOTOR 0` lo quita), la tensión de armadura se recorta
a la que deja la corriente en 2 A y el freno resta un par proporcional a la
velocidad del motor. El paso no tiene operaciones en `double`, que el ESP32
haría por software: las dos constantes del límite de corriente se calculan
una vez en `float`. El codificador genera A y B desde el ángulo del eje de
salida con los pulsos por vuelta de `PPR` (1024 por defecto); la lectura del
contador y de la cuadratura se multiplica por 1024 / PPR para conservar la
escala de la tesis. La cola ocupa 11 KB en `float`: con el motor el ESP32 usa
37 616 bytes de RAM (11.5 %) y 314 153 de flash (24 %). El Uno se compila con
`LAB_SIN_MOTOR` y no lleva ni el motor ni sus órdenes.

## Reparto en el ESP32

- Núcleo 1: tarea de control de máxima prioridad con espera activa sobre
  `esp_timer_get_time()`, y la ISR del codificador cuando la medida es `CUAD`
  con planta real. La ISR solo hace aritmética entera; el lazo usa `float` y
  va en una tarea, porque el ESP32 no admite la FPU dentro de una ISR y el
  `double` se emula por software.
- Núcleo 0: tarea serie. Lee órdenes, las pasa al núcleo 1 por una cola sin
  bloqueo y envía las muestras. Ninguna de las dos espera a la otra.
- La tarea de control mide su propio peor tiempo (ciclos de CPU) y cuenta los
  periodos vencidos; la orden `TIEMPOS?` los devuelve.

## Pines propuestos (ESP32 DevKit)

| Señal | Pin | Nota |
|---|---|---|
| Canal A del codificador | GPIO34 | Solo entrada, sin pull-up interno: 4.7 kΩ externa a 3.3 V. El CB-1024L tiene salida de colector abierto (tabla 16), así que la pull-up a 3.3 V basta aunque el codificador se alimente a 12 V |
| Canal B | GPIO35 | Igual que A |
| Voltaje al módulo ES151 | GPIO25 (DAC1) | 8 bits, 0 a 3.3 V. Hace falta una etapa con amplificador operacional a ±10 V: `Vout = 6.06 Vdac - 10`. Paso de 78 mV por código, cerca de la zona muerta de 0.1 V; para más resolución, un MCP4922 de 12 bits por SPI (GPIO23 MOSI, GPIO18 SCK, GPIO5 CS) |
| Habilitación o relé | GPIO26 | Equivale al canal digital de encendido de la tesis |
| LED | GPIO2 | Encendido al arrancar |
| Puerto serie | UART0 (USB) | 115200 baudios |

## Protocolo serie

Texto, una orden por línea terminada en `\n` (`\r` se ignora), números con
punto decimal. Cada orden recibe `OK <orden>` o `ERR <motivo>`.

| Orden | Efecto |
|---|---|
| `PID <Kp> <Ki> <Kd>` | Fija las tres ganancias |
| `KP <v>`, `KI <v>`, `KD <v>` | Fija una ganancia |
| `REF <v>` | Referencia en V, entre -10 y 10 |
| `RETARDO <s>` | La referencia vale 0 hasta ese instante (escalón con retardo, como en la tesis) |
| `MODO ABIERTO\|VELOCIDAD\|POSICION` | Lazo abierto, control de velocidad o de posición |
| `PLANTA REAL\|SIM` | Servo real o modelo calculado en el ESP32 |
| `MEDIDA TESIS\|CUAD\|IDEAL` | Método de medida de la velocidad |
| `FILTRO 0\|1` | Filtro de sentido del paso 6 de la tesis (el sentido cambia solo si dos muestras del FFD coinciden) |
| `AW 0\|1` | Antisaturación del integrador |
| `ZM <v>` | Compensación de zona muerta sumada a la acción |
| `DIST <x>` | Disturbio de 0 a 10 (solo planta simulada) |
| `MODELO IDENT\|MOTOR` | Planta simulada: ec. (7) o motor con freno (no existe en el Uno) |
| `PPR <n>` | Pulsos por vuelta del codificador, de 1 a 4096 (no existe en el Uno) |
| `RETMOTOR 0\|1` | Retardo de entrada del motor (no existe en el Uno) |
| `MUESTRA <ms>` | Periodo de las muestras, de 1 a 1000 ms |
| `INICIO`, `PARO` | Arranca (reinicia estados y tiempo) o detiene el lazo |
| `ESTADO?` | Responde `E modo=... planta=... medida=... kp=... sim=... ppr=...` |
| `TIEMPOS?` | Responde `T trabajo_max_us=... vencidos=... errores_cuad=... muestras_perdidas=...` |

Mientras corre, el equipo envía `M <t_ms> <ref> <y> <u>` cada periodo de
muestra, por ejemplo `M 1250.00 1.00000 0.50000 -0.25000`. Con 42 bytes por
línea, a 115200 baudios cabe una muestra cada 10 ms; para `MUESTRA 1` hace
falta subir a 921600 (ver `../verificacion/`).

## Construir y probar

```bash
pio run -e esp32dev                 # firmware del ESP32
pio test -e native                  # 29 pruebas en el PC
pio test -e native_float            # las mismas con float, como en el ESP32
pio run -e native                   # simulador de PC
pio run -e native_escenario         # ejecutable de paridad con el WebAssembly
pio run -e uno                      # Arduino Uno, para AVR8js en la página
python3 herramientas/prueba_punta_a_punta.py            # por un pty
python3 herramientas/prueba_punta_a_punta.py --stdio    # por stdin/stdout
cd legacy/anexo-b && make           # compila toto.c y coto.c con el stub
```

## Simulación de nivel 1

`.pio/build/native/program` es el lazo compilado para el PC con la planta
simulada. Sin opciones lee órdenes por la entrada estándar y escribe por la
salida; con `--pty` abre un pseudo-terminal y escribe su ruta en stderr, de
modo que cualquier programa que hable con un puerto serie (pyserial,
`screen`, el servidor del laboratorio) se conecta a esa ruta como si fuera
el ESP32. Con `--tiempo-real` avanza al ritmo del reloj; sin ella, tan rápido
como se lean las muestras.

`herramientas/prueba_punta_a_punta.py` corre el experimento de la sección 5.4
de la tesis (escalón de 1 V, Kp = 0.03, Ki = 0.25, Kd = 0, 6 s) con las tres
medidas y lo compara con una simulación hecha en Python con discretización
exacta por retención de orden cero. Con `MEDIDA IDEAL` las dos coinciden en
las cinco cifras que lleva el protocolo; con `TESIS` y `CUAD` la diferencia
es la cuantización de la cuenta (0.2 V) y la ventana de 10 ms.

## Arduino Uno y página web

`src/main_uno.cpp` lleva la misma `lib/labcore` a un ATmega328P de 16 MHz:
Ts = 1 ms, medida en cuadratura por INT0 (pin 2, A) e INT1 (pin 3, B), PWM de
10 bits del Timer1 en el pin 9 con u = 20 d - 10 V, protocolo serie a 115200
baudios. Arranca solo con el experimento de la sección 5.4. Usa 1714 de los
2048 bytes de RAM y 22 336 bytes de flash; con las órdenes del motor llegaba a
1774 bytes y la pila desbordaba en AVR8js (las muestras salían corruptas), por
eso `LAB_SIN_MOTOR` las deja fuera; el modelo discreto del servo no
corre en el Uno, porque vale solo con Ts = 30 us, y la planta queda en `REAL`.
En AVR8js el paso del lazo tarda como máximo 364 us (`TIEMPOS?`). En la
página los pines 2 y 3 los mueve el codificador del motor simulado en
JavaScript (1024 pulsos por vuelta) o, si se elige, el modelo identificado. El método
de la tesis, que muestrea A en cada periodo, perdería flancos a 1 ms y no se
usa en el Uno.

`lib/labweb` es una interfaz en C del lazo. Emscripten la compila a
WebAssembly para la pestaña Servo (`scripts/compilar_wasm.sh`) y el entorno
`native_escenario` la compila para el PC; `tests/test_wasm.py` compara las dos.

## Qué queda por probar con el hardware

1. Correr `TIEMPOS?` en el ESP32 con planta real, con el servo simulado y con
   `MODELO MOTOR` y `RETMOTOR 1`, y llevar `trabajo_max_us` a `SUPUESTOS` de
   `verificacion/rta.py` y a los modelos de UPPAAL y TChecker en lugar del
   supuesto de 11 us.
2. Medir la latencia de la ISR del codificador con un pin de prueba y un
   osciloscopio.
3. Confirmar cuántos pulsos por vuelta da el codificador y en qué eje está:
   la tesis solo dice resolución alta y el máximo medido es 4591.4 Hz.
4. Comprobar el sentido: la tesis toma B atrasada respecto a A como giro
   horario y salida positiva; aquí se mantiene.
5. Calibrar la etapa del DAC a ±10 V como en la tabla 9 y revisar si los
   8 bits alcanzan cerca de la zona muerta.
6. Repetir el escalón de la figura 71 con el servo real y comparar con el
   modelo.
7. Si se necesita más velocidad que la medida en la tesis, usar el contador
   de pulsos PCNT del ESP32 en lugar de la ISR (ver `../verificacion/`).
8. Mover la tarea de control a IRAM (`IRAM_ATTR`) si las fallas de caché de
   flash dan picos, y escribir el DAC por registro si `dacWrite` resulta lento.
