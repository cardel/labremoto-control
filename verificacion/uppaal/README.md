# Verificación temporal del ESP32 con UPPAAL

Dos modelos de autómatas temporizados, uno por núcleo, generados por
`generar_y_verificar.py` a partir de `plantilla_nucleo1.xml` y
`plantilla_nucleo0.xml`. Unidad de tiempo: 0.1 us.

## Núcleo 1: lazo de control e ISR del codificador

- `Reloj` libera un paso de control cada `TS` = 30 us. Si el paso anterior
  no ha terminado, marca `vencido`.
- `Control` es la tarea de control: muestrea A y B en un instante entre 0 y
  `J` después de la liberación (la espera activa tarda en verlo), ejecuta
  hasta `C_CTRL` y queda suspendida (cronómetro detenido) mientras corre la
  ISR.
- Si un periodo se libera mientras corre la ISR, la tarea pasa a `Retrasada`
  y empieza cuando la ISR termina. Corregido el 17 de diciembre de 2026: antes
  la tarea corría durante la ISR. El cambio no se ha verificado con verifyta
  (licencia vencida); la misma semántica sí se verificó en `../tchecker/`.
- `IsrCodificador` atiende un flanco pendiente de inmediato, no se puede
  interrumpir y tarda hasta `C_ENC`. Limpia el pendiente al terminar, que es
  la lectura conservadora: en el ESP32 el estado de la interrupción se limpia
  antes.
- `Codificador` produce flancos. Con `CUAD`, de A o de B separados al menos
  `DE = 1/(4 f)`; un flanco que llega con otro pendiente marca `perdido`.
  Con el método de la tesis, cambios de A separados al menos `HA = 1/(2 f)`;
  dos cambios entre dos muestras marcan `perdido`, porque un flanco de subida
  pasa sin verse.

Consultas: `A[] !vencido` (el PID nunca pierde su plazo), `A[] !perdido` (no
se pierden pulsos), `A[] not deadlock` y `sup` del tiempo de respuesta.

## Núcleo 0: envío serie

`Productor` deja una muestra cada `P_M` en una cola de 64; `Serie` duerme un
tick de FreeRTOS (1 ms) cuando la cola está vacía, formatea una línea en
`C_SER` y la UART la transmite en `T_LINEA = 42 bytes x 10 bits / baudios`.
Consulta: `A[] !desborde`.

## Supuestos de tiempo

| Parámetro | Valor | De dónde sale |
|---|---|---|
| `TS` | 30 us | Tesis, tabla 10 |
| `C_CTRL` | 11 us | Supuesto que cubre el servo y el motor. En el binario del ESP32 el camino de un paso suma unas 900 instrucciones (tarea 194, `Laboratorio::paso` 447, `ModeloMotor::paso` 105, dos veces `fraccion` 23, tres divisiones `__divsf3` de 31 cada una, `dacWrite`), sin operaciones en `double` desde el 17 de diciembre de 2026. Con 1.5 a 2 ciclos por instrucción a 240 MHz son de 6 a 8 us. En el PC el paso con el motor cuesta 1.05 veces el del servo; el supuesto anterior, 10 us, contaba un Runge-Kutta que el firmware ya no tiene |
| `J` | 1 us | Supuesto: una vuelta de la espera activa con `esp_timer_get_time()` |
| `C_ENC` | 3 us | Supuesto. Entrada y salida de la interrupción de nivel 1 de ESP-IDF y despacho de GPIO de Arduino suman unas 295 instrucciones en el binario sin contar el recorrido de `gpio_isr_loop`, más 34 de la ISR |
| `C_SER` | 20 us | Supuesto: `snprintf` de una muestra tarda 0.34 us en el PC; se toma un factor de 60 |
| f | 4591.4 Hz | Máximo medido en la tabla 4 de la tesis |
| f | 102.4 kHz | Cota pesimista: el máximo que mide el codificador, 6000 rpm (tabla 16), con 1024 pulsos por vuelta (por el nombre CB-1024). La planta no llega ahí (unos 4.6 kHz); la tesis no da los pulsos por vuelta |

Los conteos de instrucciones salen de `xtensa-esp32-elf-objdump` sobre
`.pio/build/esp32dev/firmware.elf` y son estáticos. Las medidas del PC están
en `../../firmware/herramientas/resultados/tiempos_pc.txt` y solo sirven como
cota relativa. En el ESP32 real hay que medirlos con la orden `TIEMPOS?` y
con un pin de prueba, y volver a correr el guion con esos valores.

## Correr

```bash
python3 generar_y_verificar.py
```

Escribe los modelos de cada escenario en `modelos/` y la salida en
`salida-verifyta.txt`. Si verifyta no corre, el guion lo deja anotado y
calcula las mismas propiedades por análisis de tiempo de respuesta, marcadas
como analíticas.

## Estado al 17 de diciembre de 2026

verifyta 5.0.0 responde `License does not cover verifier.` en esta máquina:
la concesión guardada en `~/.config/uppaal/` es del 29 de mayo. Los modelos
quedaron escritos y bien formados, pero no se han verificado. Para renovar,
`verifyta --key <clave>` o la interfaz gráfica, y luego correr el guion.
