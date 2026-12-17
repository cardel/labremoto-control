# Verificación temporal del firmware ESP32

Tres caminos para las mismas preguntas: ¿termina el paso de control antes del
siguiente periodo?, ¿se pierden flancos del codificador?, ¿alcanza el puerto
serie para las muestras?

| Archivo | Qué hace |
|---|---|
| `rta.py` | Análisis de tiempo de respuesta con prioridades fijas (Joseph y Pandya, con fluctuación y bloqueo), condición de pérdida de flancos y capacidad del enlace serie |
| `simular_planificacion.py` | Simulador de eventos discretos de los dos núcleos con los mismos parámetros; corre varios hiperperiodos y fases, incluida la liberación simultánea |
| `tests/` | 75 pruebas: casos de libro con resultado conocido, los escenarios y el simulador contra el análisis; `pytest` desde la raíz las corre junto con las de `tests/` |
| `uppaal/` | Modelo de autómatas temporizados; sin verificar mientras la licencia no cubra verifyta |

```bash
python3 verificacion/rta.py
python3 verificacion/simular_planificacion.py
.venv/bin/python -m pytest verificacion/tests
```

Unidad interna: 0.1 us, la del modelo UPPAAL. A tiempos iguales cuenta primero
lo que termina: el plazo se cumple si R <= Ts y un flanco se pierde si la
separación es menor que la ventana.

## Resultados con los tiempos supuestos

R es el peor tiempo de respuesta de la tarea de control. La ventana es el
tiempo máximo que un flanco espera sin atender (ISR) o el hueco máximo entre
dos muestras de A (tesis). Con tick suma el tick de FreeRTOS del núcleo 1,
que el modelo UPPAAL no tiene.

| Escenario | R análisis (us) | R simulado (us) | Plazo | Separación (us) | Ventana (us) | Flancos |
|---|---|---|---|---|---|---|
| Tesis, 4591 Hz, Ts 30 us | 12 | 12 | cumple | 108.8 | 31 | sin pérdida |
| Tesis, 102.4 kHz, Ts 30 us | 12 | 12 | cumple | 4.8 | 31 | se pierden |
| ISR, 4591 Hz, Ts 30 us | 15 | 15 | cumple | 54.4 | 3 | sin pérdida |
| ISR, 102.4 kHz, Ts 30 us | sin cota | 40.6 | se vence | 2.4 | 3 | se pierden |
| PCNT, 4591 Hz, Ts 30 us | 13 | 13 | cumple | 54.4 | no aplica | sin pérdida |
| PCNT, 102.4 kHz, Ts 30 us | 13 | 13 | cumple | 2.4 | no aplica | sin pérdida |
| Tesis, 4591 Hz, PID 1 ms | 12 | 12 | cumple | 108.8 | 1001 | se pierden |
| ISR, 4591 Hz, PID 1 ms | 15 | 15 | cumple | 54.4 | 3 | sin pérdida |
| ISR, 102.4 kHz, PID 1 ms | sin cota | 41.2 | cumple en la simulación | 2.4 | 3 | se pierden |
| PCNT, 102.4 kHz, PID 1 ms | 13 | 13 | cumple | 2.4 | no aplica | sin pérdida |
| ISR, 4591 Hz, Ts 30 us, con tick | 18 | 18 | cumple | 54.4 | 6 | sin pérdida |
| PCNT, 102.4 kHz, Ts 30 us, con tick | 16 | 16 | cumple | 2.4 | no aplica | sin pérdida |

Donde el análisis da cota, la simulación desde el instante crítico la alcanza
exactamente. Con ISR a 102.4 kHz el análisis no converge porque supone una ISR
por flanco, 3 us cada 2.4 us (carga 1.25); en la simulación los flancos que llegan
con el bit puesto se funden y no disparan ISR, así que la tarea de control
termina, pero ya se perdieron flancos. Con PCNT a 102.4 kHz el filtro de pulsos
tiene que quedar por debajo de 389 ciclos de APB y entre lecturas caben 418
flancos de los 32 767 del contador. La tabla completa, con tick en los veinte
escenarios, sale de los dos guiones.

| Serie | B/s pedidos | B/s del enlace | Cola de 64 |
|---|---|---|---|
| Muestras cada 10 ms, 115200 | 4200 | 11520 | 1 como máximo |
| Muestras cada 1 ms, 115200 | 42000 | 11520 | se llena a los 88 ms |
| Muestras cada 1 ms, 921600 | 42000 | 92160 | 1 simulada, cota 2 |

Límites con los mismos supuestos: el paso de control cabe hasta 29 us con el
método de la tesis y hasta 26 us con ISR a 4591 Hz (23 us con tick); la ISR no
pierde flancos a 4591 Hz si dura hasta 54.4 us y a 102.4 kHz solo hasta 2.4 us;
el método de la tesis aguanta A hasta 16 129 Hz (14 706 Hz con tick).

`C_CTRL` subió de 10 a 11 us el 17 de diciembre de 2026, cuando el firmware ganó el motor
con freno (cuatro estados y una cola de 2862 muestras). El paso del motor ya no hace
operaciones en `double`, que el ESP32 resuelve por software: el límite de corriente usa dos
constantes en `float` calculadas al configurar, y `fraccion()` usa `floorf`. En el PC
(`firmware/herramientas/resultados/tiempos_pc.txt`, con `float`) el paso completo con el
motor y el freno en 3 cuesta 1.05 veces el del servo en la mediana y 1.03 en el percentil 99.
Es una cota relativa; el valor absoluto sigue siendo un supuesto. Con 11 us ningún veredicto
de las tablas cambió respecto de los 10 us anteriores.

Tres lecturas que el análisis toma del lado pesimista:

- 102.4 kHz es el máximo que mide el codificador (6000 rpm de la tabla 16 con 1024 pulsos),
  no una velocidad que la planta alcance: la tabla 4 llega a 4591 Hz.
- La separación 1/(4f) entre flancos de A y B supone 90° de fase y ciclo útil de 50 %; un
  codificador con error de fase da separaciones menores. El modo de la tesis también supone
  un ciclo útil de 50 %.
- `limpia="fin"` supone que el bit pendiente se limpia al salir de la ISR. En las versiones
  recientes de ESP-IDF la interrupción por flanco lo limpia al entrar; falta fijar la versión
  del núcleo Arduino-ESP32 y medirlo (fila de la tabla siguiente).

## Tiempos que hay que medir en el ESP32

| Parámetro | Supuesto | Cómo medirlo |
|---|---|---|
| `C_CTRL`, paso de control | 11 us, con el servo o con el motor | `trabajo_max_us` de la orden `TIEMPOS?`, con `MODELO MOTOR` y `RETMOTOR 1` además del servo |
| `J`, una vuelta de la espera activa | 1 us | pin de prueba que cambia en cada vuelta, o diferencia entre lecturas seguidas de `esp_timer_get_time()` |
| `C_ENC`, ISR con entrada y salida | 3 us | analizador lógico entre el flanco de A y un pin que la ISR baja al salir |
| Momento en que se limpia el bit pendiente | al terminar | dos flancos de un generador cada vez más juntos; cambia la ventana de B + C a B |
| `C_TICK`, tick de FreeRTOS en el núcleo 1 | 3 us | mayor hueco entre dos lecturas de la espera activa |
| `B_CRIT`, interrupciones apagadas | 0 | el mismo hueco, sin codificador |
| `C_SER`, formatear una línea | 20 us | ciclos con `esp_cpu_get_cycle_count()` alrededor de `snprintf` |
| `C_PCNT`, leer el contador | 1 us | ciclos alrededor de la lectura |
| Pulsos por vuelta del CB-1024L | 1024 | hoja del fabricante; la tesis no los da |

Con los valores medidos se cambian en `SUPUESTOS` de `rta.py` y se corren de
nuevo los guiones y las pruebas.

Referencias: M. Joseph y P. Pandya, Finding response times in a real-time
system, The Computer Journal 29(5), 1986. N. Audsley, A. Burns, M. Richardson,
K. Tindell y A. Wellings, Applying new scheduling theory to static priority
pre-emptive scheduling, Software Engineering Journal 8(5), 1993. A. Burns y
A. Wellings, Real-Time Systems and Programming Languages.
