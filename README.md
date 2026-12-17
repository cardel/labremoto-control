# labremoto-control

Reconstrucción en Python de los modelos del trabajo de grado *Diseño y construcción de un
prototipo de laboratorio remoto y virtual para educación en fundamentos de control usando
herramientas de libre distribución*, de Carlos Andrés Delgado Saavedra (Ingeniería
Electrónica, Universidad del Valle, 2010), dirigido por Edinson Franco Mejía y codirigido por
Jhon Sandoval. En 2010 el laboratorio corría sobre RTAI, Scicos y una tarjeta NI-6229, con
un servosistema de motor DC y codificador incremental y un filtro Butterworth analógico.

El repositorio tiene cuatro partes:

- `src/labremoto/`: los modelos de la tesis (servo en velocidad y en posición, zona muerta,
  saturación, freno, filtro de cuarto orden), una interfaz `Planta` con su versión simulada
  de paso fijo y un PID discreto con antiwindup. Cada coeficiente cita su página.
- `firmware/`: el lazo de control en C++ (`lib/labcore`) para ESP32, Arduino Uno y PC, con
  las pruebas de equivalencia con el anexo B. Su modelo del servo sale de un encabezado que
  se genera desde `web/modelos.json`.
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

El freno se modela como un tope a la velocidad, porque la tesis solo mide la velocidad
máxima que alcanza el motor con cada valor del freno.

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
saturación, contra el modelo discreto de la ec. (7) a 30 µs. Se escogen Kp, Ki, Kd, la
referencia, el lazo de velocidad o de posición, el freno y la medición: el contador de la
tesis con ventana de 100 Hz o de 1 Hz, la cuadratura o la salida ideal del modelo. Muestra la
respuesta, la acción de control, las métricas y el Bode del lazo abierto. Diez segundos de
simulación, 333 mil pasos, tardaron 8 ms en chromium sin pantalla sobre un Ryzen 7 7435HS.

![Pestaña Servo](figuras/web_servo.png)

**Filtro.** El Butterworth armado con los componentes de la figura 32: Bode del modelo,
respuesta a un seno de frecuencia y amplitud ajustables con el modelo discreto, y el mismo
circuito en [CircuitJS](https://www.falstad.com/circuit/), de Paul Falstad, dentro de un
marco, con la fuente senoidal y dos osciloscopios. Antes de abrir el marco la página comprueba
que falstad.com responde; si no, lo oculta y lo dice, y el Bode y la respuesta a un seno siguen
calculándose en el navegador (`node scripts/probar_web.mjs --sin-red` lo prueba).

![Pestaña Filtro](figuras/web_filtro.png)

**Microcontrolador.** Un Arduino Uno emulado con [AVR8js](https://github.com/wokwi/avr8js)
(MIT) corre el `.hex` de `firmware/src/main_uno.cpp`, la misma `lib/labcore` con Ts de 1 ms y
medida en cuadratura por INT0 e INT1. El servo, en JavaScript, lee el PWM de 10 bits del
pin 9 con un filtro RC de 5 ms y devuelve los canales A y B por los pines 2 y 3. Se ven la
placa y los LED de `@wokwi/elements`, la gráfica del lazo, el monitor serie con el protocolo
del firmware y los registros del ATmega328P. En el emulador el paso del lazo tarda como
máximo 364 µs de los 1000 µs del periodo (orden `TIEMPOS?`); los 30 µs de la tesis no caben en
un AVR de 16 MHz sin unidad de punto flotante.

![Pestaña Microcontrolador](figuras/web_micro.png)

### Regenerar lo que carga la página

Lo generado se versiona, así que el visitante no construye nada. Para regenerarlo:

| Orden | Qué escribe | Requiere |
|---|---|---|
| `make modelo` | `web/modelos.json`, `modelos.js` y el encabezado `firmware/lib/labcore/src/modelo_servo_generado.h` | el entorno de Python |
| `make wasm` | `web/wasm/labservo.js`, con el `.wasm` incrustado | Emscripten (`source ~/emsdk/emsdk_env.sh`) |
| `make uno` | `web/firmware/uno.hex` y `uno_hex.js` | PlatformIO |
| `make vendor` | `web/vendor/`: avr8js, la placa y el LED de `@wokwi/elements` y sus licencias | node y npm |
| `make web` | las cuatro anteriores | |
| `make probar-web` | capturas `figuras/web_*.png` y `figuras/prueba_web.json` | chromium |

Las pruebas que amarran la página al firmware:

- `tests/test_wasm.py` corre seis escenarios con el WebAssembly en node y con el ejecutable
  de PC `pio run -e native_escenario`; las muestras coinciden hasta 1e-9 (la diferencia
  medida es cero).
- `tests/test_avr.py` corre el Uno en AVR8js con node: el escalón de 1 V llega a 1 V, la
  velocidad arranca negativa por el cero de fase no mínima de la ec. (7) y el paso cabe en el
  periodo. Comprueba además que el `.hex` de la página es el que compila `pio run -e uno`.
- `tests/test_firmware_modelo.py` falla si el encabezado del firmware no coincide con
  `web/modelos.json`.
- `scripts/probar_web.mjs` abre la página con chromium sin pantalla y falla si la consola
  registra un error.

## Siguiente paso

`Planta` tiene tres operaciones: aplicar una entrada, avanzar un intervalo y leer la salida.
Una `PlantaSerie` que hable con un microcontrolador por puerto serie puede implementarlas y
reemplazar a `PlantaSimulada` sin tocar el PID ni las corridas.
