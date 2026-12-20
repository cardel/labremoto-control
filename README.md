# labremoto-control

Tesis de pregrado de Carlos Andrés Delgado Saavedra en Ingeniería Electrónica (Universidad
del Valle, 2010), rehecha en 2026: modelos en Python, firmware para ESP32, laboratorio
virtual en el navegador y verificación temporal. La página está en
https://cardel.github.io/labremoto-control/ y la tesis, resumida en Markdown, en
[`docs/tesis/`](docs/tesis/README.md).

Reconstrucción en Python de los modelos del trabajo de grado *Diseño y construcción de un
prototipo de laboratorio remoto y virtual para educación en fundamentos de control usando
herramientas de libre distribución*, de Carlos Andrés Delgado Saavedra (Ingeniería
Electrónica, Universidad del Valle, 2010), dirigido por Edinson Franco Mejía y codirigido por
Jhon Sandoval. En 2010 el laboratorio corría sobre RTAI, Scicos y una tarjeta NI-6229, con
un servosistema de motor DC y codificador incremental y un filtro Butterworth analógico.

El repositorio tiene cinco partes:

- `src/labremoto/`: los modelos de la tesis (servo en velocidad y en posición, zona muerta,
  saturación, freno, filtro de cuarto orden), un motor DC físico con freno y codificador
  ajustado a ellos (`motor.py`), una interfaz `Planta` con sus versiones simuladas de paso
  fijo y un PID discreto con antiwindup. Cada coeficiente cita su página.
- `firmware/`: el lazo de control en C++ (`lib/labcore`) para ESP32, Arduino Uno y PC, con
  las pruebas de equivalencia con el anexo B. Sus modelos del servo y del motor salen de dos
  encabezados que se generan desde `web/modelos.json`.
- `web/`: la página del laboratorio, con tres pestañas que corren en el navegador y una que
  manda el experimento a un banco por MQTT, con ingreso, prácticas guiadas y descarga de datos.
- `verificacion/`: los plazos del firmware del ESP32, con análisis de tiempo de respuesta,
  un simulador de la planificación, TChecker y un modelo en UPPAAL.
- `docs/remoto-emqx.md` y `docs/referencias.md`: el banco remoto por MQTT y la literatura
  reciente sobre laboratorios remotos.
- `docs/tesis/`: la tesis de 2010 en Markdown (ficha, hardware, modelos, software,
  resultados) y las erratas encontradas al rehacerla.

Las páginas que se citan son las impresas al pie del documento; la del PDF es esa más 14.

## Cómo correrlo

Requisitos, con las versiones con que se probó:

| Herramienta | Versión probada | Para qué |
|---|---|---|
| Python | 3.12 o posterior (`pyproject.toml`) | modelos, pruebas y figuras |
| uv | cualquiera reciente | crear el entorno `.venv`, que usa el `Makefile` |
| PlatformIO | el de `pip install platformio` | firmware: pruebas Unity, ejecutables de PC y `.hex` del Uno; la primera corrida descarga las plataformas atmelavr y espressif32 (red) y usa el compilador de C++ del sistema |
| node y npm | node 22 en la integración continua y 26 en local | `tests/test_web.py`, `test_wasm.py`, `test_avr.py` y `make vendor` (red) |
| Emscripten | 7.0.5, instalado con emsdk en `~/emsdk` | `make wasm` |
| Chromium o Chrome | el del sistema; otra ruta con la variable `CHROMIUM` | `make probar-web` |

```bash
uv venv .venv && uv pip install --python .venv/bin/python -e ".[dev]"
make pruebas                                       # firmware, pytest con cobertura y punta a punta
.venv/bin/ruff check . && .venv/bin/ruff format --check .
.venv/bin/python scripts/figuras_tesis.py          # figuras en figuras/
.venv/bin/labremoto-exportar                       # web/modelos.json, modelos.js y referencia.json
```

`make pruebas` compila primero el firmware y luego corre pytest: 178 pruebas pasan y 7 son
`xfail` estrictos. `pytest` solo, sin el firmware compilado, salta las que lo necesitan y
lo avisa al final con el número de saltadas. El laboratorio se abre con `web/index.html` en
cualquier navegador, también desde el disco.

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

El término en s² de la ec. (7), 6.027e-15, se pierde al pasar a espacio de estados;
`test_termino_cuadratico_del_numerador_es_despreciable` acota su efecto en 1e-9.

Con el modelo identificado el freno se modela como un tope a la velocidad, porque la tesis
solo mide la velocidad máxima que alcanza el motor con cada valor del freno. El tope recorta
la salida y no el estado, que sigue creciendo por dentro; al soltar el freno la salida salta.
Ese estado no es físico. El motor físico de la sección siguiente modela el freno como un par.

## Motor con freno

`src/labremoto/motor.py` reemplaza la función de transferencia por un modelo físico del
servosistema, para simular el banco sin el hardware. Tiene cuatro estados: la corriente de
armadura, la velocidad del motor, la torsión del resorte y la velocidad del eje de salida.

Las ecuaciones son las del control por armadura, y la tesis selecciona el control por campo
(p. 31 y 32). La misma tesis dice que el motor es de imán permanente (p. 30), mide la
relación del reductor con control por armadura (tablas 2 y 3) y cuenta que el freno sube la
corriente de armadura hasta 2 A (p. 39), lo que no ocurre con la armadura a corriente
constante del control por campo de los libros. Para lo que se ajusta, las dos formas son
equivalentes: el control por campo de Kuo, con el rozamiento `bm = Kt Ke / R` en lugar de
la fuerza contraelectromotriz, da la misma función de transferencia y el mismo ajuste a la
ec. (7) (RMS de 0.0370 V en los dos; `matrices_campo()` y
`test_control_por_campo_da_el_mismo_ajuste`). No son equivalentes la corriente ni el límite
de 2 A: aquí son variables de un accionamiento por armadura equivalente, no medidas del
ES151. Con control por campo nada limita la corriente a 2 A, el tope con el freno lo pone la
entrada saturada y el coeficiente del freno tendría que ser de 1.2 a 1.8 veces mayor (freno
de 2 a 10) para la misma velocidad final; la velocidad final no cambia.

```
L di/dt   = Ka u - R i - Ke wm
Jm dwm/dt = Kt i - bm wm - (k d + cs (wm/n - wl))/n - cf(x) wm
dd/dt     = wm/n - wl
Jl dwl/dt = k d + cs (wm/n - wl) - bl wl
```

El resorte y el volante son la carga resonante de la sección 3.2.1.3 (p. 33). El freno de la
figura 24 es un disco entre imanes; la p. 39 dice que su fuerza sale de corrientes parásitas,
se opone al par del motor y lleva la corriente de armadura a 2 A cuando la velocidad es
máxima. El modelo toma ese par como opuesto y proporcional a la velocidad del motor,
`-cf(x) wm`, que es el supuesto de un freno de corrientes parásitas a baja velocidad; la
tesis no dice cómo depende de la velocidad. El módulo de potencia limita la corriente a 2 A
(tabla 15): la tensión de armadura se recorta a `Ke wm ± R imax`. `cf(x)` se calibra para que la velocidad final con la
entrada saturada sea la de la ec. (8). El codificador genera A y B desde el ángulo del eje de
salida con los pulsos por vuelta que se pidan (1024 del CB-1024L por defecto); con 1024, el
canal A da 500 Hz por voltio, la escala de la p. 63.

| Parámetro | Valor | Origen |
|---|---|---|
| Reductor n | 30 | p. 32, tablas 2 y 3 |
| Kt = Ke | 0.0382 N m/A | supuesto: 24 V a 6000 rpm, la velocidad máxima con control por campo (p. 31 y tabla 15); constante equivalente |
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

Las cuatro primeras filas son el resultado del ajuste, no una comprobación aparte; la tabla 5
no entra al ajuste, y las dos del freno se cumplen por construcción de `coeficiente_freno`.

| Dato | Ec. (7) o tesis | Motor | Ajuste |
|---|---|---|---|
| Escalón de 1 V, RMS frente a la ec. (7) | | 0.037 V, R² 0.9992, error máximo 0.17 V | residuo del ajuste |
| Pico del escalón | 6.47 V a 0.73 s (fig. 27: 6.5 V a 0.8 s) | 6.49 V a 0.73 s | residuo del ajuste |
| Ganancia en continua | 4.85 V/V | 4.84 V/V | residuo del ajuste, 0.1 % |
| Polos | -4.44 y -0.875 ± 6.47j | -4.95, -0.865 ± 6.52j y -993 | residuo del ajuste |
| Resonancia, tabla 5 | 11 V en 1.0 Hz | 11.3 V en 1.02 Hz | comprobación; los polos salen del ajuste |
| Tabla 5, 43 filas | la ec. (7) cumple 34 | cumple 28 | comprobación: pierde 2.1, 2.9, 3.0 y de 3.6 a 4.0 Hz |
| Velocidad máxima con el freno de 2 a 10, ec. (8) | 3.24 a 0.526 V | la misma, con 2 A | calibración |
| Freno en 1, ec. (8) | 7.09 V | 7.09 V con 0.71 A | calibración, la limita la tensión |

La ec. (7) tiene un cero en s = +13.39 rad/s (-68.42 s + 916.1): el escalón arranca hacia
abajo antes de subir. Un motor DC con carga elástica no tiene ceros en el semiplano derecho,
así que el motor no puede reproducir ese tramo. Sin nada más, el mejor ajuste queda con
RMS de 0.20 V y un pico de 6.00 V. Hay dos maneras de cubrir el cero, y las dos están en
`motor.py`:

- Retardo puro a la entrada, ajustado en 86 ms. El cero se parece al primer término de la
  aproximación de un retardo, `1 - s/13.39` frente a `e^(-s/13.39)`, y en la figura 27 la
  medida queda plana hasta unos 0.2 s después del escalón (lectura a ojo). Los 86 ms quedan
  entre los 75 ms de 1/13.39 y ese arranque; se ajustaron a la ec. (7), no a la medida. La
  tesis no dice de dónde sale el tiempo muerto: puede ser el compensador del módulo ES151
  (figura 23), el arranque con rozamiento seco o el juego del reductor, que las tablas 2 y 3
  sugieren con relaciones entre 26.6 y 40.6. La ventana de 10 ms del contador explica de 5 a
  15 ms, no 86.
- El factor `(1 - s/13.39)` de la ec. (7) en cascada con el motor, sin retardo
  (`ajustar(con_retardo=False, cero=True)`). No es físico, pero da la forma de la ec. (7):
  RMS de 0.0024 V frente a 0.037 V, con el subimpulso de -0.15 V, menor que un conteo de
  0.2 V, que la medida no podía mostrar.

| Comparación | Retardo de 86 ms | Factor (1 - s/13.39) |
|---|---|---|
| Escalón de la ec. (7), RMS | 0.037 V | 0.0024 V |
| Pico del escalón | 6.49 V a 0.73 s | 6.47 V a 0.73 s |
| Arranque | plano hasta 86 ms | baja a -0.15 V y cruza cero hacia 0.19 s |
| Tabla 5, filas que cumple (de 43) | 28 | 34, las mismas que la ec. (7) |
| Corriente, límite de 2 A y freno | físicos | no: el factor deriva la entrada y un escalón pediría un impulso de tensión |

El retardo es el que el motor usa por defecto en Python, en el firmware y en la página. El
factor reproduce mejor la ec. (7) y la tabla 5, pero el motor existe para simular el freno y
la corriente, y con el factor la entrada al accionamiento deja de ser física; para seguir la
ec. (7) al pie de la letra está el modelo identificado. El retardo se puede apagar en la
página y en el firmware (`RETMOTOR 0`), y entonces el motor responde sin él.

Lo que el motor no reproduce o hace distinto de la tesis:

- En 2.1 y 3 Hz la magnitud del motor cae a 0.55 y 0.17 V, frente a 0.8 y 0.4 V medidos, y
  en 2.9 Hz y de 3.6 a 4.0 Hz queda por debajo de la mitad de lo medido. La causa es el cero de la
  ec. (7): el factor |1 - jω/13.39| vale 1.37 en 2 Hz y 1.73 en 3 Hz y sube la magnitud por
  encima de 13 rad/s, y el retardo, que es pasatodo, no lo da. El cuarto polo del motor, en
  -993 rad/s, aporta un factor de 0.9998 en 3 Hz.
- Con el freno, la carga oscila. Al frenar el eje del motor, el volante sigue girando contra
  el resorte, que no tiene amortiguamiento: con el PI de la p. 82 y el freno en 3, la
  velocidad de salida baja a -0.17 V y 15 s después todavía se aparta 0.02 V de 1 V. Es un
  límite declarado del modelo: la tesis no midió la respuesta en el tiempo con el freno, así
  que no se puede contrastar. Dar a `cs` valores hasta 4e-3 N m s/rad no cambia el ajuste
  del escalón ni quita la oscilación. La página abre la pestaña Servo con el freno en 3.
- La ganancia es la misma en los dos sentidos. En la tabla 4 el lado negativo es cerca de 8 %
  más rápido (2530.4 frente a 2340.8 Hz con 1 V) y la tabla 6 también es asimétrica; el
  freno se calibra solo con la entrada saturada en +1.8 V.
- Antes de llegar a la velocidad final, el motor frenado pasa por encima de ella (hasta 1.9
  veces con el freno en 10); la ec. (8) es la velocidad final.
- Kt de la tabla 15 es 0.0033 con unidades N/m. Con ese valor el motor giraría a 69 000 rpm
  en vacío con 24 V, así que se tomó el de 24 V a 6000 rpm. Con él, la entrada de 1.8 V que
  satura la tabla 4 pediría 30.7 V de armadura, por encima de los 24 V nominales. Es otro
  síntoma de que el banco trabaja con control por campo, donde el flujo baja para pasar de
  4200 rpm; la tensión de armadura del modelo es la de su accionamiento equivalente.
- La tesis no dice en qué eje va el codificador. Con 1024 pulsos y V = f/500, los 4340 Hz
  de la tabla 4 son 254 rpm: cerca de los 200 rpm del eje de salida (tabla 15) y lejos de los
  6000 rpm del motor. Por eso va en el eje de salida, después del resorte; la tabla 5 tampoco
  muestra la antirresonancia que tendría la medida del lado del motor.

El bucle del motor está escrito cuatro veces, con paridad comprobada: en Python
(`PlantaMotor`, `crear_planta("motor")`), en el firmware (`lib/labcore/src/planta_motor.h`,
orden `MODELO MOTOR`), en el WebAssembly de la pestaña Servo y en JavaScript para el Uno de
la pestaña Microcontrolador (`web/sim.js`, `crearMotor`). Todos leen los coeficientes de
`web/modelos.json`, que escribe Python; la física (matrices y discretización) vive solo en
Python y la valida solo el ajuste a la ec. (7). Las pruebas que los amarran:

- `tests/test_motor.py`: ajuste, variante con el cero, control por campo, ec. (7), tabla 5,
  ec. (8), retardo, límite de corriente y codificador (500 Hz por voltio con 1024 y con 256
  pulsos; sentido de giro).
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
| Pico del escalón de 1 V, fig. 27 (p. 37) | 6.5 V a 0.8 s | 6.47 V a 0.73 s | sí |
| Valor final del escalón, fig. 27 | 4.9 V | 4.85 V | sí |
| Pico de resonancia, tabla 5 (p. 38) | 11 V en 1.0 Hz | 11.55 V en 1.010 Hz | sí |
| Tabla 5, las 43 filas | | 34 dentro de un conteo (0.2 V) más 5 %, y de la mitad de lo medido en las filas de 0.4 V o menos | no en 0.6 a 0.8 y 1.1 a 1.6 Hz |
| Tabla 5 en los flancos de la resonancia | 6.4 V en 1.1 Hz | 9.5 V | no |
| Tabla 6 frente a la ec. (8) | 20 filas | error máximo de 16.9 %; fuera de las dos columnas con 5 % de lectura en 3, 9 y 10 | así ajustó la tesis |
| Filtro, f0 y Q de las dos etapas | 2 kHz, Butterworth | 1.99 kHz, Q 1.31 y 0.54 | sí |
| Tabla 7 hasta 1.8 kHz | 20 filas | 19 dentro de 5 % más 0.01 | no en 800 Hz |
| Tabla 7 desde 2 kHz | 0.5 en 3 kHz | 0.19 en 3 kHz | no |
| Ec. (10) frente a la tabla 7 | 0.99 en 500 Hz | 0.64 en 500 Hz | no |
| PI de la p. 82, primer máximo, fig. 72 | 0.85 a 0.9 s | 0.83 a 1.0 s (modelo lineal) | sí |
| PI, periodo de oscilación, fig. 72 | cerca de 1 s | 1.03 s | sí |
| PI, amplitud tardía, fig. 72 | 1.06 hacia 4.9 s | 1.02 a 5.0 s | no |
| PI, fig. 73, modelo lineal | primer máximo 1.02 a 1.1 s; pico 1.06 a 2.1 s; 2 % hacia 3.5 s | 0.83 a 1.0 s; 1.04 a 2.97 s; 4.6 s | no |
| PI, fig. 73, con zona muerta | lo mismo | pico 1.15 a 2.11 s; 6.3 s | no |
| PI, pico en el servo real, fig. 71 (p. 82) | 1.4 | 1.15; 1.20 medido con el contador de la tesis | no |

La p. 83 dice que las figuras 72 (RTAI) y 73 (XMLLAB) son el mismo modelo con el mismo PI y
que los resultados son similares, pero no concuerdan: la 72 tiene el primer máximo en 0.85 a
0.9 s y la 73 pasa por 1.0 en 1 s y tiene el primer máximo en 1.02. El modelo lineal
reproduce la 72; ninguna de las dos simulaciones reproduce la 73.

Las filas que no coinciden quedan en las pruebas como `xfail` estricto, con la causa probable
o con la causa no establecida:

- La columna de frecuencia de la tabla 5 dice rad/s, pero la figura 29 (p. 39) pone el mismo
  pico en 1 Hz y el par de polos del modelo tiene parte imaginaria de 6.47 rad/s; se lee en
  Hz. La resonancia medida es más angosta y asimétrica que la del modelo: 9.8 V en 0.9 Hz y
  6.4 V en 1.1 Hz, frente a 9.5 V en las dos. Con 1 Vpp la velocidad cambia de sentido en
  cada ciclo y en el escalón que ajustó IDENT no, así que la holgura del reductor, el
  rozamiento seco y el detector de sentido (p. 64) solo intervienen en la prueba senoidal.
  Causa no establecida.
- La ec. (10) impresa tiene cuatro polos reales (644, 874, 1609 y 2065 Hz). Solo su
  coeficiente de s³ coincide con el de los componentes de la figura 32; los demás no, y no
  reproduce la tabla 7. El laboratorio usa el filtro de los componentes.
- De 2 a 2.7 kHz la tabla 7 queda por encima del Butterworth (0.75 frente a 0.56 en
  2.2 kHz), y entre 3.0 y 3.3 kHz cae de 0.5 a 0.11, unos 300 dB por década, que ningún filtro
  lineal de cuarto orden da: lo probable es un error de medición o de transcripción en
  3 kHz. Desde 3.3 kHz se queda en 0.1 V, que parece el piso de la medición. En 800 Hz la
  medida (0.94) queda por debajo de la de 1 kHz (0.95), y un Butterworth no sube entre las
  dos.
- La figura 72 es el mismo modelo con el mismo PI, y su oscilación decae cerca de 0.8 por
  periodo frente a 0.61 de los polos del lazo (-0.48 ± 6.07j). La diferencia está en cómo
  se hizo la emulación en RTAI (realización del PI, integrador o paso), no en la planta; la
  zona muerta no la explica, porque en régimen la entrada vale 0.21 V. Causa no establecida.
- La tesis no dice que la figura 73 lleve la zona muerta. Con ella el PI arranca tarde y la
  integral acumulada sube el pico a 1.15.
- En la figura 71 el servo real sube a 1.4. Con el contador de la tesis dentro del lazo
  (firmware de PC, `test_contador_de_la_tesis_en_el_lazo_no_da_el_pico_de_la_figura71`) la
  medida llega a 1.20, un conteo de 0.2 V sobre el pico de 1.15 de la planta. El contador
  explica una parte; falta otra causa.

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
simulación, 333 mil pasos, tardaron 8 ms en chromium sin pantalla sobre un Ryzen 7 7435HS:
es lo que la página muestra en la métrica de cálculo y lo que `make probar-web` guarda en
`figuras/prueba_web.json`, y cambia con la máquina y con cada corrida.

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
máximo 364 µs de los 1000 µs del periodo (orden `TIEMPOS?`; la cifra es orientativa y
depende del emulador); los 30 µs de la tesis no caben en
un AVR de 16 MHz sin unidad de punto flotante.

![Pestaña Microcontrolador](figuras/web_micro.png)

### Regenerar lo que carga la página

Lo generado se versiona, así que el visitante no construye nada. Para regenerarlo:

| Orden | Qué escribe | Requiere |
|---|---|---|
| `make modelo` | `web/modelos.json`, `modelos.js` y los encabezados `modelo_servo_generado.h` y `modelo_motor_generado.h` de `firmware/lib/labcore/src/` | el entorno de Python |
| `make wasm` | `web/wasm/labservo.js`, con el `.wasm` incrustado | Emscripten 7.0.5 con emsdk en `~/emsdk` (`./emsdk install 7.0.5 && ./emsdk activate 7.0.5`) |
| `make uno` | `web/firmware/uno.hex` y `uno_hex.js` | PlatformIO |
| `make vendor` | `web/vendor/`: avr8js, la placa y el LED de `@wokwi/elements` y sus licencias | node y npm, con red |
| `make web` | las cuatro anteriores | |
| `make probar-web` | capturas `figuras/web_*.png` y `figuras/prueba_web.json` | chromium (o la ruta en `CHROMIUM`) |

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

## Licencia y cita

Apache 2.0 (`LICENSE`). Las librerías copiadas en `web/vendor/` conservan las suyas (MIT).
Para citarlo, `CITATION.cff`.
