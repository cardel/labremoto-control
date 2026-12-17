# Hardware del prototipo

El capítulo 3 y el anexo A de la tesis (p. 29 a 48, 94 y 95) describen el
hardware. Tiene cuatro grupos: los equipos de laboratorio (servosistema y
filtro), la tarjeta de adquisición, la cámara y los servidores. La tarjeta es la
pieza central, porque por ella pasan todas las señales entre los equipos y el
software (figura 39, p. 47).

## Servosistema

Es el servo educacional ES151 de Feedback Inc., disponible en el Laboratorio de
Automática (p. 30). El texto lo llama también EST151. La tesis especifica por
separado sus componentes.

### Motor y reductor

El motor es de corriente directa con imán permanente. El módulo de potencia del
ES151 permite controlarlo por corriente de armadura o por campo. Con un
tacómetro de contacto Shimpo DT-105A, de 0,1 rpm de precisión, la tesis midió
4200 rpm como velocidad máxima con control por armadura y 6000 rpm con control
por campo, y escogió el control por campo por su mayor rango (p. 31).

El manual da una reducción de 1 a 30. Para comprobarla, la tesis midió la
velocidad del rotor y la del eje de salida con el mismo tacómetro (tablas 2 y 3,
p. 32). Las relaciones medidas van de 26,58 a 40,58, con promedios de 33,45 a
2,5 V (motor saturado) y 33,51 a 1 V (zona lineal). Como el contacto del
tacómetro frena un poco el rotor, la tesis adopta el valor de fábrica, 30 a 1.

| Tabla 15 (p. 94), motor | Valor |
|---|---|
| Voltaje de operación | 24 V |
| Máxima velocidad | 6000 rpm |
| Reductor mecánico | 1 a 30 |
| Velocidad máxima en el reductor | 200 rpm |
| Máxima corriente de operación | 3 A |
| Constante de torque | 0,0033 N/m (así impresa) |
| Máxima corriente de armadura | 2 A |

La tabla 15 no es coherente consigo misma; el detalle está en
[actualizacion-2026.md](actualizacion-2026.md#erratas-y-discrepancias-de-la-tesis).

### Driver y codificador

El módulo de potencia y señal del ES151 convierte la red de 120 V a 60 Hz en la
tensión continua del motor (p. 33). También ajusta controladores en cascada y
PID, pero el prototipo solo lo usa para alimentar el motor, ajustar el cero y
acondicionar la señal de entrada que llega de la tarjeta a un sumador del
módulo (p. 34, figura 23).

La velocidad se mide con un codificador incremental rotatorio CB-1024LC. Sus
canales A y B entran a dos líneas digitales de la tarjeta, y el software cuenta
flancos para obtener la velocidad; la posición sale de integrar esa velocidad
por software (p. 34).

| Tabla 16 (p. 94), codificador CB-1024L | Valor |
|---|---|
| Voltaje de operación | 12 V |
| Máximo valor medible | 6000 rpm |
| Resolución | Alta |
| Salida | colector abierto |
| Grado de protección | IP50 |

La tesis no da los pulsos por vuelta ni dice en qué eje va montado el
codificador.

### Carga y freno

La carga es un resorte conectado a la salida del reductor, con una masa al otro
extremo: la carga resonante de la figura 22 (p. 33). El disturbio lo aplica un
freno electromagnético (figura 24, p. 34). Su escala va de 1 a 10 y no tiene
unidades; en ángulo, la posición 0 equivale a 0° y la 10 a 45° (p. 40). Según la
p. 39, el freno ejerce una fuerza contraria al par del motor que se deriva de
corrientes parásitas; reduce la velocidad máxima y lleva la corriente de
armadura a 2 A cuando la velocidad es máxima. La tesis advierte que el
servosistema se recalienta si el freno actúa mucho tiempo y recomienda valores
pequeños en experimentos largos (p. 41).

Las mediciones de zona muerta, rango lineal, respuesta en frecuencia y efecto del
freno están en [modelos.md](modelos.md).

## Filtro analógico

Para el estudio de filtros, la tesis diseña con FilterLab un Butterworth paso
bajo de cuarto orden con frecuencia de corte de 2000 Hz (p. 41). Son dos etapas
Sallen-Key de ganancia unitaria; los componentes de la figura 32 son estos:

| Etapa | R1 | R2 | C1 (realimentación) | C2 (a tierra) |
|---|---|---|---|---|
| 1 | R11 = 5,49 kΩ | R12 = 7,5 kΩ | C11 = 0,033 µF | C12 = 0,0047 µF |
| 2 | R21 = 13,7 kΩ | R22 = 17,8 kΩ | C21 = 0,0056 µF | C22 = 0,0047 µF |

Al montarlo se agregaron dos circuitos (figura 34, p. 42): un seguidor de
voltaje a la salida y un interruptor de encendido. El interruptor es un
optoacoplador que, a través de un transistor, excita un relé sobre la fuente de
12 V, de modo que el filtro solo está energizado mientras se usa. El filtro
ocupa tres canales de la tarjeta: una salida analógica para la señal, una
entrada analógica para leer la respuesta y una línea digital para el relé
(p. 43).

## Tarjeta de adquisición

La adquisición usa una tarjeta NI-PCI 6229 de National Instruments con la
bornera SC-2345 (p. 44). En Linux la maneja el controlador COMEDI con el módulo
NI PCIMIO (p. 51).

| Tabla 8 (p. 44), canales | Salidas analógicas | Entradas analógicas | E/S digitales |
|---|---|---|---|
| Servomotor, posición y velocidad | 1 | 0 | 2 |
| Filtro analógico | 1 | 1 | 1 |
| Total | 2 | 1 | 3 |

En los diagramas de Scicos (p. 66 y 68), el servo recibe la señal por la salida
analógica 0 y entrega A y B por las líneas digitales 0 y 1; la línea 2 quedó
reservada para un futuro interruptor del motor. El filtro recibe la señal por la
salida analógica 1, se lee por la entrada analógica 0 y se enciende con la línea
digital 3.

Para comprobar la salida analógica, la tesis pidió tensiones de −2 V a 2 V en
pasos de 0,1 V y las midió con un multímetro (tabla 9, p. 45). El error fue de
3,00 % en 0,1 V, de 2,00 % en −0,1 V y de 1,00 % a 1,82 % en el resto. Los
extremos medidos fueron 9,64 V y −9,65 V, y la tesis recomienda trabajar entre
0,1 V y 9 V en magnitud.

| Tabla 17 (p. 94), NI-PCI 6229, tal como está impresa | Valor |
|---|---|
| Entradas analógicas | 2 |
| Salidas analógicas | 16 |
| Rango máximo de E/S analógicas | −10 V a 10 V |
| Rango mínimo de E/S analógicas | −200 mV a 200 mV |
| Resolución | 16 bits |
| Muestreo de entrada analógica | 250 kS/s |
| Actualización de salida | 833 kS/s |
| E/S digitales | 8, TTL |
| Contadores y temporizadores | 2, hasta 20 MHz |
| Conector | 68 pines, SCSI tipo II |

## Video

El servosistema se observa con una cámara web Genius Messenger 310 y el servidor
Motion (p. 45, 76 y 77). Motion se configuró con salida JPEG, 30 cuadros por segundo
y 640 × 480 píxeles, y escucha en el puerto 8081.

| Tabla 18 (p. 95), cámara | Valor |
|---|---|
| Sensor | CMOS de 300 mil píxeles |
| Interfaz | USB 1/1.1 |
| Video | 30 cuadros por segundo a 640 × 480 |
| Tamaños de imagen | 1280 × 960 interpolado, 640 × 480, 352 × 288, 320 × 240, 176 × 144 y 160 × 120 |

## Servidores

Los servidores de aplicación son equipos Dell Precision 690 de la plataforma
PERI (p. 46). Hay cuatro, cada uno con su tarjeta de adquisición; el prototipo
usa dos, uno para los procesos físicos y otro para la emulación sobre modelos.

| Tabla 19 (p. 95), servidor | Valor |
|---|---|
| Modelo | Dell Precision 690 |
| Procesadores | 2 Intel Xeon de cuatro núcleos |
| Memoria | 4 GB |
| Tarjeta de red | 1GB Fast Ethernet 2.0 (así impresa) |
| Disco | 2 de 80 GB |
| Año de fabricación | 2006 |
| Costo | 14.000.000, sin unidad en la tesis |

## Qué reemplaza el repositorio

En 2026 la tarjeta NI y los servidores con RTAI se sustituyen por un ESP32 que
corre el lazo de control y habla con el PC por puerto serie
([firmware/](../../firmware/)). Las constantes de este capítulo que usa el
código (zona muerta, saturación, rango de ±10 V, reducción de 30, corriente de
2 A) están en [`modelos.py`](../../src/labremoto/modelos.py) y
[`motor.py`](../../src/labremoto/motor.py), cada una con su página.
