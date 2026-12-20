# Pruebas y conclusiones

Los capítulos 5 y 6 de la tesis (p. 78 a 88) reportan las pruebas del prototipo
y cierran con las conclusiones y el trabajo futuro.

## Retardos en el servidor

La tesis midió el comportamiento de RTAI en el servidor `peri3` con tres
pruebas que trae el paquete (p. 78 y 79). Las cifras de la tabla son las que da
el texto; la última columna resume lo que muestra el registro impreso de cada
prueba.

| Prueba | Qué mide | Texto de la tesis | Registro impreso |
|---|---|---|---|
| latency | retardo entre el micronúcleo y el procesador, periodo de 100 µs | máximo 38 µs, promedio 20 µs | `lat max` de 5906 a 38 347 ns; `lat avg` de 76 a 163 ns |
| switches | cambio de contexto con 10 tareas | 1,2 µs en promedio | 1202, 1225 y 1394 ns según el mecanismo |
| preempt | retardo de las interrupciones de usuario | máximo 15 µs, promedio 5 µs | `lat max` 5633 ns; `jit fast` 15 701 ns |

De ahí la tesis concluye que el retardo esperado del sistema operativo durante
la ejecución de un proceso es de 40 µs. Las pruebas desde el propio servidor
mostraron que RTAI, por tener la mayor prioridad, vuelve lento el resto del
sistema, y que abrir muchos programas a la vez puede forzar un reinicio; la
tesis recomienda dedicar el servidor a RTAI (p. 80).

## Retardos de red

Los experimentos remotos se hicieron desde computadores de la universidad, con
los datos exportados de QRtaiLAB a MATLAB para graficarlos (p. 80). La oficina de
telecomunicaciones de la universidad bloqueaba `ping`, así que la tesis estimó
el retardo con Wireshark: 14 ms en promedio sobre 10 tramas (p. 81).

Para ver el efecto de ese retardo, la tesis corrió el modelado del servo
(escalón de 1 V con un segundo de retardo, 5 s) desde el servidor y desde un
computador de escritorio. Al superponer las dos curvas coincidieron (figura
70, p. 81). No se pudo probar desde fuera de la universidad, porque la red no
abría puertos hacia el exterior.

## Equipo real frente a los laboratorios virtuales

La sección 5.4 (p. 82 a 85) repite dos experimentos en los tres modos.

El primero es el control de velocidad del servo con un PI, $K_p = 0.03$,
$K_i = 0.25$ y $K_d = 0$, ante un escalón de 1 V. La figura 71 es el servo real,
la 72 la emulación en RTAI sobre la ec. (7) y la 73 la simulación en XMLLab. La
tesis los describe como similares y señala más ruido en el servo real.

El segundo es el modelado del filtro con una senoidal de 1 V a 8 Hz (figuras 74
a 76). En el filtro real hubo que agregar un segundo de retardo para dar tiempo
al relé de encendido. Los tres resultados son parecidos, y en el real se observa
menos ruido que en el control de velocidad del servo (p. 85).

La tesis atribuye el ruido de los experimentos con el servo a la vibración de la
carga resonante y al ruido del codificador (p. 85), y concluye que los modelos
del capítulo 3 son buenas aproximaciones.

## Lo que reproduce el repositorio

La tesis no tabula sobrepaso ni tiempos de las figuras 71 a 73; las cifras de la
columna de la tesis son lecturas a ojo de las imágenes, guardadas en
[`datos_tesis.py`](../../src/labremoto/datos_tesis.py). El repositorio simula el
mismo PI sobre la ec. (7) discretizada a 30 µs, con y sin la zona muerta y la
saturación de la tabla 4.

| Dato | Lectura de la figura | Repositorio |
|---|---|---|
| Figura 72, primer máximo | 0,85 cerca de 0,9 s | 0,83 en 1,0 s, modelo lineal |
| Figura 72, periodo de la oscilación | cerca de 1 s | 1,03 s |
| Figura 72, amplitud tardía | 1,06 cerca de 4,9 s | 1,02 en 5,0 s; el modelo amortigua más |
| Figura 73, primer máximo | 1,02 cerca de 1,1 s | ningún modelo lo da |
| Figura 73, máximo | 1,06 cerca de 2,1 s | lineal: 1,04 en 2,97 s; con zona muerta: 1,15 en 2,11 s |
| Figura 71, servo real | máximo cercano a 1,4 | 1,15 con zona muerta; 1,20 con el contador de la tesis en el lazo |
| Error final | cero en las tres figuras | menor que 0,01 |

El modelo lineal reproduce el arranque de la figura 72, que según la tesis usa
el mismo modelo y el mismo PI que la 73; las dos figuras no concuerdan entre sí.
Las filas que no coinciden quedan como pruebas `xfail` estrictas en
[`tests/test_pid_tesis.py`](../../tests/test_pid_tesis.py), cada una con su causa
probable o con la indicación de que no se estableció. La figura
[`pid_velocidad.png`](../../figuras/pid_velocidad.png) muestra las dos
simulaciones con las lecturas de las figuras 72 y 73.

## Conclusiones de la tesis

El capítulo 6 (p. 86 a 88) sostiene, en resumen, lo siguiente:

- Un laboratorio remoto se puede armar con casi cualquier equipo del que se pueda
  leer una variable y al que se pueda aplicar una entrada, y la tarjeta de
  adquisición es la mejor forma de comunicarse con él.
- La identificación con software da buenas aproximaciones, pero en sistemas de
  alto orden no son exactas, de modo que estrategias como la cancelación de polos
  y ceros no se pueden usar en el prototipo.
- RTAI, con Scilab y COMEDI, sirve tanto para procesos físicos como para
  emulación de modelos, y que Scicos genere código C permite cambiar los
  parámetros de un diagrama desde la web. XMLLab da una interfaz de simulación
  cuyos resultados se parecen a los del proceso real.
- Los tres modos responden igual, lo que permite una secuencia de
  aprendizaje: simulación y emulación para principiantes, equipos reales para
  avanzados. El relé del filtro muestra que los equipos pueden energizarse solo
  mientras se usan.

La tesis reconoce como limitación no haber podido usar JRtaiLAB, que habría
integrado la generación del proceso y la visualización en el navegador.
QRtaiLAB es una aplicación aparte y más difícil de usar, aunque grafica mejor y
no depende del navegador. Sobre la actualización de los servidores, registra el
paso de 1 a 4 núcleos y un muestreo mínimo de 10 µs en lugar de 0,1 ms; el
sistema nuevo, además, se reinicia solo ante un fallo.

## Trabajo futuro que propuso la tesis

La tesis deja estas tareas (p. 87 y 88):

1. Conseguir permisos o un proveedor de internet para usar el laboratorio desde
   fuera de la universidad, y medir entonces los retardos; a partir de ahí,
   operar remotamente los servos y plantas del Laboratorio de Automática.
2. Diseñar un sistema real de protección y de encendido y apagado automático de
   los equipos, a partir del relé del filtro.
3. Hacer una aplicación portátil o instalable para simular sin estar conectado al
   laboratorio, y sumar experimentos, por ejemplo de control de potencia o de
   procesamiento digital de señales.
4. Cuando salga una versión de RtaiXML compatible, probar JRtaiLAB, integrarlo a
   las páginas de los experimentos y pasar la plataforma de PHP 4 a PHP 5,
   donde cambió la autenticación con cookies; y conseguir una cámara web o IP de
   mejor calidad.

Varias de estas tareas son las que retoma la versión de 2026; la relación está
en [actualizacion-2026.md](actualizacion-2026.md).
