# labremoto-control

Reconstrucción en Python de los modelos del trabajo de grado *Diseño y construcción de un
prototipo de laboratorio remoto y virtual para educación en fundamentos de control usando
herramientas de libre distribución*, de Carlos Andrés Delgado Saavedra (Ingeniería
Electrónica, Universidad del Valle, 2010), dirigido por Edinson Franco Mejía y codirigido por
Jhon Sandoval. En 2010 el laboratorio corría sobre RTAI, Scicos y una tarjeta NI-6229, con
un servosistema de motor DC y codificador incremental y un filtro Butterworth analógico.

El repositorio tiene cuatro partes:

- `src/labremoto/`: los modelos de la tesis (servo en velocidad y en posición, zona muerta,
  saturación, freno, filtro de cuarto orden), un motor DC físico con freno y codificador
  ajustado a ellos (`motor.py`), una interfaz `Planta` con sus versiones simuladas de paso
  fijo y un PID discreto con antiwindup. Cada coeficiente cita su página.
- `firmware/`: el lazo de control en C++ (`lib/labcore`) para ESP32, Arduino Uno y PC, con
  las pruebas de equivalencia con el anexo B. Sus modelos del servo y del motor salen de dos
  encabezados que se generan desde `web/modelos.json`.
- `web/`: la página del laboratorio, con tres pestañas que corren en el navegador.
- `verificacion/`: modelos temporales en UPPAAL del firmware del ESP32.

Las páginas que se citan son las impresas al pie del documento; la del PDF es esa más 14.

## Cómo correrlo

```bash
uv venv .venv && uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/python -m pytest --cov=labremoto        # pruebas y cobertura
.venv/bin/ruff check . && .venv/bin/ruff format --check .
.venv/bin/python scripts/figuras_tesis.py          # figuras en figuras/
.venv/bin/labremoto-exportar                       # web/modelos.json, modelos.js y referencia.json
```

El laboratorio se abre con `web/index.html` en cualquier navegador, también desde el disco.
La prueba `tests/test_web.py` corre `web/sim.js` con node, si está instalado, y lo compara
con Python; `make pruebas` corre además las del firmware y las de la página.

## Modelos

| Modelo | Origen en la tesis | En el código |
|---|---|---|
| Servo, velocidad | ec. (7), p. 37: (6.027e-15 s² − 68.42 s + 916.1) / (s³ + 6.187 s² + 50.33 s + 188.9) | `servo_velocidad()` |
| Servo, posición | integrador por software sobre la velocidad, p. 68 | `crear_planta("servo_posicion")` |
| Zona muerta | ±0.1 V, p. 35 | `zona_muerta()` |
| Saturación de entrada | la tabla 4 deja de crecer en 1.8 V y −1.9 V, p. 35 | `saturacion_servo()` |
| Freno | Vmax(x) = a · 7.09 · x^(−1.13), ec. (8) y (9), p. 40 | `velocidad_maxima_disturbio()` |
| Filtro | Sallen-Key de la figura 32, p. 41 (Butterworth de 2 kHz) | `filtro_componentes()` |
| Filtro, ec. impresa | ec. (10), p. 42 | `filtro_ec10()` |
| Codificador | 100 Hz de refresco, cuentas entre 5, p. 63 | `velocidad_medida()` |
| Muestreo | 30 µs, p. 54 | `PERIODO_MUESTREO_S` |
| PID | Kp, Ki y Kd en paralelo, p. 62 y p. 82 | `PIDDiscreto` |

Con el modelo identificado el freno se modela como un tope a la velocidad, porque la tesis
solo mide la velocidad máxima que alcanza el motor con cada valor del freno. El motor físico
de la sección siguiente lo modela como un par.

## Motor con freno

`src/labremoto/motor.py` reemplaza la función de transferencia por un modelo físico del
servosistema, para simular el banco sin el hardware. Tiene cuatro estados: la corriente de
armadura, la velocidad del motor, la torsión del resorte y la velocidad del eje de salida.

```
L di/dt   = Ka u - R i - Ke wm
Jm dwm/dt = Kt i - bm wm - (k d + cs (wm/n - wl))/n - cf(x) wm
dd/dt     = wm/n - wl
Jl dwl/dt = k d + cs (wm/n - wl) - bl wl
```

El resorte y el volante son la carga resonante de la sección 3.2.1.3 (p. 33). El freno de la
figura 24 es un disco entre imanes; la p. 39 dice que su fuerza sale de corrientes parásitas,
se opone al par del motor y lleva la corriente de armadura a 2 A cuando la velocidad es
máxima. Por eso el freno es un par opuesto y proporcional a la velocidad del motor,
`-cf(x) wm`, y el módulo de potencia limita la corriente a 2 A (tabla 15): la tensión de
armadura se recorta a `Ke wm ± R imax`. `cf(x)` se calibra para que la velocidad final con la
entrada saturada sea la de la ec. (8). El codificador genera A y B desde el ángulo del eje de
salida con los pulsos por vuelta que se pidan (1024 del CB-1024L por defecto); con 1024, el
canal A da 500 Hz por voltio, la escala de la p. 63.

| Parámetro | Valor | Origen |
|---|---|---|
| Reductor n | 30 | p. 32, tablas 2 y 3 |
| Kt = Ke | 0.0382 N m/A | supuesto: 24 V a 6000 rpm (p. 31 y tabla 15) |
| R | 8 Ω | supuesto: 24 V entre 3 A (tabla 15) |
| L | 8 mH | supuesto: constante eléctrica de 1 ms |
| imax | 2 A | tabla 15 y p. 39 |
| bm, cs, bl | 0 | el escalón no los distingue del amortiguamiento de la fuerza contraelectromotriz |
| Ka | 17.03 V/V | ajustado |
| Jm | 2.749e-5 kg m² | ajustado |
| k | 0.4861 N m/rad | ajustado |
| Jl | 0.01516 kg m² | ajustado |
| Retardo de entrada | 85.9 ms | ajustado |

Los cinco valores ajustados salen de mínimos cuadrados sobre el escalón de 1 V de la ec. (7)
durante 5 s, la corrida de la p. 36 (`motor.ajustar()`, figura `figuras/motor_ajuste.png`). R,
L y Kt solo cambian la escala de las inercias y del resorte: el escalón fija cuatro
combinaciones de los parámetros, no cada uno.

| Dato | Ec. (7) o tesis | Motor | Coincide |
|---|---|---|---|
| Escalón de 1 V, RMS frente a la ec. (7) | | 0.037 V, R² 0.9992, error máximo 0.17 V | sí |
| Pico del escalón | 6.47 V a 0.73 s (fig. 27: 6.5 V a 0.7 s) | 6.49 V a 0.73 s | sí |
| Ganancia en continua | 4.85 V/V | 4.84 V/V | sí, 0.1 % |
| Polos | -4.44 y -0.875 ± 6.47j | -4.95, -0.865 ± 6.52j y -993 | sí |
| Resonancia, tabla 5 | 11 V en 1.0 Hz | 11.3 V en 1.02 Hz | sí |
| Tabla 5 fuera de los flancos | 32 filas | 30 dentro de 0.2 V + 5 % | no en 2.1 y 3 Hz |
| Velocidad máxima con el freno de 2 a 10, ec. (8) | 3.24 a 0.526 V | la misma, con 2 A | sí, por calibración |
| Freno en 1, ec. (8) | 7.09 V | 7.09 V con 0.71 A | sí, lo limita la tensión |

La ec. (7) tiene un cero en s = +13.39 rad/s (-68.42 s + 916.1): el escalón arranca hacia
abajo antes de subir. Un motor DC con carga elástica no tiene ceros en el semiplano derecho,
así que el motor no puede reproducir ese tramo. Sin nada más, el mejor ajuste queda con
RMS de 0.20 V y un pico de 6.00 V. El cero se parece al primer término de la aproximación de
un retardo, `1 - s/13.39` frente a `e^(-s/13.39)`, y en la figura 27 la respuesta medida
empieza unos 0.2 s después del escalón (lectura a ojo): el modelo lleva un retardo puro a la
entrada, ajustado en 86 ms, cerca de 1/13.39 = 75 ms. La tesis no dice de dónde sale; puede ser el
compensador del módulo ES151 (figura 23), el arranque con rozamiento o la ventana de 10 ms
del contador. El retardo se puede apagar en la página y en el firmware (`RETMOTOR 0`), y
entonces el motor responde sin él.

Lo que el motor no reproduce o hace distinto de la tesis:

- En 2.1 y 3 Hz la magnitud del motor cae a 0.55 y 0.17 V, frente a 0.8 y 0.4 V medidos; el
  motor tiene cuatro polos y la ec. (7) tres.
- Con el freno, la carga oscila. Al frenar el eje del motor, el volante sigue girando contra
  el resorte, que no tiene amortiguamiento: con el PI de la p. 82 y el freno en 3, la
  velocidad de salida baja a -0.17 V y 15 s después todavía se aparta 0.02 V de 1 V. La
  tesis no midió la respuesta en el tiempo con el freno, así que esto no se puede contrastar;
  dar a `cs` valores hasta 4e-3 N m s/rad no cambia el ajuste del escalón ni quita la
  oscilación.
- Antes de llegar a la velocidad final, el motor frenado pasa por encima de ella (hasta 1.9
  veces con el freno en 10); la ec. (8) es la velocidad final.
- Kt de la tabla 15 es 0.0033 con unidades N/m. Con ese valor el motor giraría a 69 000 rpm
  en vacío con 24 V, así que se tomó el de 24 V a 6000 rpm. Con él, la entrada de 1.8 V que
  satura la tabla 4 pediría 30.7 V de armadura, por encima de los 24 V nominales.
- La tesis no dice en qué eje va el codificador. Con 1024 pulsos y V = f/500, los 4340 Hz
  de la tabla 4 son 254 rpm: cerca de los 200 rpm del eje de salida (tabla 15) y lejos de los
  6000 rpm del motor. Por eso va en el eje de salida, después del resorte; la tabla 5 tampoco
  muestra la antirresonancia que tendría la medida del lado del motor.

El mismo motor corre en Python (`PlantaMotor`, `crear_planta("motor")`), en el firmware
(`lib/labcore/src/planta_motor.h`, orden `MODELO MOTOR`), en el WebAssembly de la pestaña
Servo y en JavaScript para el Uno de la pestaña Microcontrolador (`web/sim.js`,
`crearMotor`). Todos leen los coeficientes de `web/modelos.json`. Las pruebas que los amarran:

- `tests/test_motor.py`: ajuste, ec. (7), tabla 5, ec. (8), retardo, límite de corriente y
  codificador (500 Hz por voltio con 1024 y con 256 pulsos; sentido de giro).
- `tests/test_wasm.py`: cinco escenarios del motor con WebAssembly en node y con el
  ejecutable de PC (diferencia 0.0), y el firmware de PC frente a `PlantaMotor` en lazo
  abierto con freno (velocidad y corriente dentro de 2e-13).
- `tests/test_web.py`: `web/sim.js` frente a Python con el PI de la p. 82, con y sin freno
  (diferencia 0.0 en las muestras guardadas).
- `firmware/test/test_planta`: ganancia, retardo, freno de la ec. (8) con 2 A, codificador y
  lazo cerrado con las tres medidas y 1024 y 256 pulsos, en `double` y en `float`.

![Ajuste del motor](figuras/motor_ajuste.png)

![Freno del motor](figuras/motor_freno.png)

## Tesis frente a reproducción

Las cifras de figuras son lecturas a ojo; las de tablas, transcritas.

| Dato | Tesis | Reproducción | Coincide |
|---|---|---|---|
| Ganancia estática, tabla 4 (p. 35), con V = f/500 | 5.02 V/V | 4.85 V/V | sí, 3.5 % |
| Pico del escalón de 1 V, fig. 27 (p. 37) | 6.5 V a 0.7 s | 6.47 V a 0.73 s | sí |
| Valor final del escalón, fig. 27 | 4.9 V | 4.85 V | sí |
| Pico de resonancia, tabla 5 (p. 38) | 11 V en 1.0 Hz | 11.5 V en 1.03 Hz | sí |
| Tabla 5 fuera de la resonancia | 32 filas | todas dentro de 0.2 V + 5 % | sí |
| Tabla 5 en los flancos de la resonancia | 6.4 V en 1.1 Hz | 9.5 V | no |
| Tabla 6 frente a la ec. (8) | 20 filas | error máximo de 17 % | sí, como la tesis |
| Filtro, f0 y Q de las dos etapas | 2 kHz, Butterworth | 1.99 kHz, Q 1.31 y 0.54 | sí |
| Tabla 7 hasta 1.8 kHz | 20 filas | dentro de 0.06 | sí |
| Tabla 7 desde 2 kHz | 0.5 en 3 kHz | 0.19 en 3 kHz | no |
| Ec. (10) frente a la tabla 7 | 0.99 en 500 Hz | 0.64 en 500 Hz | no |
| PI de la p. 82, primer máximo, fig. 72 | 0.85 a 0.9 s | 0.83 a 1.0 s (modelo lineal) | sí |
| PI, periodo de oscilación, fig. 72 | cerca de 1 s | 1.03 s | sí |
| PI, pico y establecimiento, fig. 73 | 1.06; cerca de 4 s | 1.04; 4.6 s (lineal) | sí |
| PI, tiempo de pico, fig. 73 | 2.1 s | 2.11 s (con zona muerta) | sí |
| PI, pico con zona muerta, fig. 73 | 1.06 | 1.15 | no |
| PI, amplitud tardía, fig. 72 | 1.06 hacia 4.9 s | 1.02 a 5.0 s | no |
| PI, pico en el servo real, fig. 71 (p. 82) | 1.4 | 1.15 | no |

Las filas que no coinciden quedan en las pruebas como `xfail` estricto, con la causa probable:

- La columna de frecuencia de la tabla 5 dice rad/s, pero la figura 29 (p. 39) pone el mismo
  pico en 1 Hz y el modelo resuena en 6.47 rad/s; se lee en Hz. Aun así, la resonancia medida es
  más angosta que la del modelo, que IDENT ajustó a un escalón de 5 s cuantizado a 0.2 V.
- La ec. (10) impresa tiene cuatro polos reales (644, 874, 1609 y 2065 Hz). Solo su
  coeficiente de s³ coincide con el de los componentes de la figura 32; los demás no, y no
  reproduce la tabla 7. El laboratorio usa el filtro de los componentes.
- Por encima de 2 kHz la tabla 7 cae más despacio que cualquier Butterworth de cuarto orden y
  desde 3.3 kHz se queda en 0.1 V, que parece el piso de la medición.
- En el lazo con el PI, la zona muerta retrasa el arranque y la integral acumulada sube el
  sobrepaso a 15 %. La figura 72 muestra una oscilación de 1 Hz que casi no decae y la figura
  71 un pico de 1.4 con el ruido del contador; ningún modelo de la tesis da esas dos cosas.

Lo que no se reproduce: la aproximación de tercer orden del filtro que usó XMLLAB (p. 76) no
trae coeficientes en el texto.

## Página web

Enlace previsto en GitHub Pages: <https://cardel.github.io/labremoto-control/>. El flujo
`.github/workflows/pages.yml` publica `web/` cuando `pruebas.yml` pasa en `main`. La página
carga todo desde el repositorio; solo el circuito de CircuitJS viene de falstad.com. Un enlace
con `#servo`, `#filtro` o `#micro` abre esa pestaña, y los de la versión anterior
(`#servo_velocidad+freno`, `#servo_posicion`) siguen sirviendo.

**Servo.** El código C++ de `firmware/lib/labcore` compilado a WebAssembly con Emscripten:
codificador virtual, contador de flancos de la tesis, cuadratura x4, PID, zona muerta y
saturación, contra el modelo discreto de la ec. (7) a 30 µs o contra el motor con freno. Se
escogen la planta, Kp, Ki, Kd, la referencia, el lazo de velocidad o de posición, el freno
(de 1 a 10, en pasos de 0.5), los pulsos por vuelta del codificador (de 16 a 2048), el
retardo de entrada del motor y la medición: el contador de la tesis con ventana de 100 Hz o
de 1 Hz, la cuadratura o la salida ideal del modelo. Muestra la respuesta, la acción de
control, la corriente de armadura del motor, las métricas y el Bode del lazo abierto. El
enlace `#servo+motor+freno` abre el motor con el freno puesto. Diez segundos de
simulación, 333 mil pasos, tardaron 8 ms en chromium sin pantalla sobre un Ryzen 7 7435HS.

![Pestaña Servo](figuras/web_servo.png)

![Pestaña Servo con el motor y el freno](figuras/web_servo_motor.png)

**Filtro.** El Butterworth armado con los componentes de la figura 32: Bode del modelo,
respuesta a un seno de frecuencia y amplitud ajustables con el modelo discreto, el lazo
cerrado con PID de la página anterior (Kp, Ki, Kd y referencia, con `web/sim.js`, que se
prueba contra Python), y el mismo
circuito en [CircuitJS](https://www.falstad.com/circuit/), de Paul Falstad, dentro de un
marco, con la fuente senoidal y dos osciloscopios. Antes de abrir el marco la página comprueba
que falstad.com responde; si no, lo oculta y lo dice, y el Bode y la respuesta a un seno siguen
calculándose en el navegador (`node scripts/probar_web.mjs --sin-red` lo prueba).

![Pestaña Filtro](figuras/web_filtro.png)

**Microcontrolador.** Un Arduino Uno emulado con [AVR8js](https://github.com/wokwi/avr8js)
(MIT) corre el `.hex` de `firmware/src/main_uno.cpp`, la misma `lib/labcore` con Ts de 1 ms y
medida en cuadratura por INT0 e INT1. La planta, en JavaScript, lee el PWM de 10 bits del
pin 9 con un filtro RC de 5 ms. Con el motor (opción por defecto), los canales A y B que
llegan a los pines 2 y 3 los genera el codificador simulado de 1024 pulsos por vuelta desde
el ángulo del eje; con el modelo identificado, salen de 500 Hz por voltio. Se ven la
placa y los LED de `@wokwi/elements`, la gráfica del lazo, el monitor serie con el protocolo
del firmware y los registros del ATmega328P. En el emulador el paso del lazo tarda como
máximo 364 µs de los 1000 µs del periodo (orden `TIEMPOS?`); los 30 µs de la tesis no caben en
un AVR de 16 MHz sin unidad de punto flotante.

![Pestaña Microcontrolador](figuras/web_micro.png)

### Regenerar lo que carga la página

Lo generado se versiona, así que el visitante no construye nada. Para regenerarlo:

| Orden | Qué escribe | Requiere |
|---|---|---|
| `make modelo` | `web/modelos.json`, `modelos.js` y los encabezados `modelo_servo_generado.h` y `modelo_motor_generado.h` de `firmware/lib/labcore/src/` | el entorno de Python |
| `make wasm` | `web/wasm/labservo.js`, con el `.wasm` incrustado | Emscripten (`source ~/emsdk/emsdk_env.sh`) |
| `make uno` | `web/firmware/uno.hex` y `uno_hex.js` | PlatformIO |
| `make vendor` | `web/vendor/`: avr8js, la placa y el LED de `@wokwi/elements` y sus licencias | node y npm |
| `make web` | las cuatro anteriores | |
| `make probar-web` | capturas `figuras/web_*.png` y `figuras/prueba_web.json` | chromium |

Las pruebas que amarran la página al firmware:

- `tests/test_wasm.py` corre once escenarios, cinco con el motor, con el WebAssembly en node
  y con el ejecutable de PC `pio run -e native_escenario`; las muestras coinciden hasta 1e-9
  (la diferencia medida es cero).
- `tests/test_avr.py` corre el Uno en AVR8js con node, con el motor y con el modelo
  identificado: el escalón de 1 V llega a 1 V, el motor no se mueve en los primeros 80 ms
  (su retardo de entrada), la corriente no pasa de 2 A y el paso cabe en el periodo. Comprueba además que el `.hex` de la página es el que compila `pio run -e uno`.
- `tests/test_firmware_modelo.py` falla si los encabezados del firmware no coinciden con
  `web/modelos.json`.
- `scripts/probar_web.mjs` abre la página con chromium sin pantalla y falla si la consola
  registra un error.

## Siguiente paso

`Planta` tiene tres operaciones: aplicar una entrada, avanzar un intervalo y leer la salida.
Una `PlantaSerie` que hable con un microcontrolador por puerto serie puede implementarlas y
reemplazar a `PlantaSimulada` sin tocar el PID ni las corridas.
