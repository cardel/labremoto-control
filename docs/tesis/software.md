# Software del prototipo

El capítulo 4 de la tesis (p. 49 a 77) divide el software en dos partes
(figura 40, p. 49); los anexos B a E lo complementan. La primera maneja los equipos: sistema operativo,
núcleo de tiempo real, controlador de la tarjeta y diagramas de Scicos. La
segunda es la interfaz con el usuario, en tres modos: remoto, virtual emulado y
virtual simulado.

## Sistema operativo y tiempo real

Los servidores corren Ubuntu 9.04 (p. 50). Sobre Linux va RTAI 3.7.1, un
micronúcleo que ejecuta procesos con más prioridad que el propio sistema
operativo; PERI usaba la versión 3.4. El prototipo usa siete módulos de RTAI:

| Módulo | Función en el prototipo |
|---|---|
| RTAI HAL | abstracción del hardware para que los procesos usen el micronúcleo |
| RTAI LXRT | servicios de RTAI en espacio de usuario |
| RTAI FIFO | entrada y salida entre un proceso y el micronúcleo |
| RTAI MBX | buzones de mensajes entre procesos |
| RTAI MSG | mensajes entre aplicaciones RTAI |
| RTAI SEM | semáforos para variables compartidas |
| RTAI NETRPC | socket para que un cliente remoto se conecte a un proceso RTAI |

La tarjeta NI-PCI 6229 se maneja con COMEDI, el controlador libre de tarjetas de
adquisición para Linux, con el módulo NI PCIMIO; RTAI lo usa desde sus procesos
de tiempo real a través de RTAI COMEDI (p. 51).

## Scicos y el toolbox de RTAI

La tesis usa ScicosLab Gtk 4.3, una variante de Scilab centrada en Scicos, el
editor de diagramas de bloques (p. 51 y 52). Scicos es el centro del software:
ahí se generan las señales, se procesan las que llegan de la planta y se
calcula el control. Al instalar RTAILAB aparece en Scicos una paleta de bloques
de RTAI (figura 43); el prototipo usa cinco:

| Bloque | Uso |
|---|---|
| RTAI SCOPE | ver señales mientras corre una emulación |
| RTAI COMEDI | leer y escribir canales analógicos y digitales de la tarjeta |
| RTAI STEP | generar un escalón |
| RTAI SIN | generar una senoidal |
| C RTAI BLOCK | escribir un bloque propio en C |

Un diagrama `.cos` compilado produce dos archivos en C: uno con la estructura de
bloques y otro con las funciones escritas por el usuario (p. 53). La tabla 10
(p. 54 y 55) describe el primero: encabezados, la función que fija el tiempo de
muestreo y el retardo de inicio (30 µs en los dos, `return(0.00003)`), las
declaraciones de bloques y variables, el arreglo `RPAR` con los parámetros de
cada bloque y las conexiones entre bloques. Como los parámetros quedan
comentados por bloque dentro de `RPAR`, un diagrama sirve de plantilla: la
página del laboratorio cambia los valores que ingresa el estudiante y genera el
proceso de tiempo real, que RTAI llama *target* (p. 77 y 87).

## Integración con PERI

La tesis agregó a PERI un grupo de herramientas, *Laboratorio remoto y
virtual*, con cinco entradas (figura 45, p. 57): laboratorio remoto, laboratorio
virtual emulado y laboratorio virtual simulado, cada uno con el modelado del
servo, su control de velocidad y de posición, y el modelado y control del
filtro; un módulo de ayuda, y un módulo de administración visible solo para
profesores y administradores.

La reserva de PERI se amplió para tomar los equipos 3 y 4 a la vez (p. 57 y
58). El equipo 3 atiende los procesos remotos y el laboratorio simulado; el 4,
el laboratorio emulado. Los cambios en la base de datos, alojada en el equipo 1,
son los de la tabla 11:

| Cambio | Para qué |
|---|---|
| atributo `autorizado` en `peri_usuarios` | saber si un estudiante puede usar el laboratorio remoto |
| tabla `cursos_profesores` | qué cursos dicta cada profesor, para que autorice a sus estudiantes; dos claves foráneas a `peri_cursos` y `peri_usuarios` |
| tabla `lab_experimentos` | los experimentos disponibles |
| tabla `tiempo_target` | duraciones de ejecución en minutos, para una lista seleccionable |
| entrada en `peri_herramientas` | que el laboratorio sea un proceso reservable |

Hubo que abrir el gestor de base de datos del equipo 1 a los equipos 3 y 4. El
manual del anexo D aclara que los modos remoto y emulado piden reserva y el
simulado no (p. 102).

### Perfiles de usuario

La tesis define tres perfiles (p. 58 y 59, figura 46). El estudiante usa el
laboratorio con reserva y con autorización de un profesor o del administrador.
El profesor también reserva y, además, autoriza o desautoriza estudiantes de sus
cursos. El administrador usa el laboratorio sin reserva, asigna cursos a los
profesores y conserva los privilegios que ya tenía en PERI: crear usuarios y
administrar turnos.

### JRtaiLAB y QRtaiLAB

PERI conectaba a sus usuarios con JRtaiLAB, un applet de Java que habla con RTAI
a través del servidor RtaiXML. RtaiXML, en su versión 0.9, no soportaba RTAI
3.7.1, y Michele Basso, uno de los desarrolladores de RTAI, confirmó que
trabajaban en ello (p. 59). La tesis optó por QRtaiLAB, una aplicación de
escritorio en C que se conecta a los procesos de RTAI. El grupo japonés
FreeHils, liderado por Yositake, la había llevado a Windows integrando RTAI
NETRPC, MSG y MBX, de modo que funciona en un equipo sin RTAI (p. 60). En Linux
el estudiante la corre con Wine (p. 80).

### Actualización de los servidores 3 y 4

La tesis pasó los equipos 3 y 4 de Knoppix 5 con RTAI 3.4 a Ubuntu 9.04 con RTAI
3.7.1; los equipos 1 y 2 se quedaron como estaban por la dependencia de JRtaiLAB
(p. 60 y 61).

| Tabla 12 (p. 61) | Knoppix, RTAI 3.4 | Ubuntu 9.04, RTAI 3.7.1 |
|---|---|---|
| Núcleos detectados, de 8 | 1 | 4 (con los 8 es inestable) |
| Mínimo tiempo de muestreo | 0,1 ms | 10 µs |
| Ante un fallo | se bloquea y hay que reiniciar a mano | se reinicia solo |
| IPv6 | no | sí |
| USB | sí, con fallas | completo |

Instalar RTAI obliga a deshabilitar la administración avanzada de energía, así
que los equipos dejan de apagarse solos.

## Experimentos disponibles

En la página del laboratorio el estudiante escoge el experimento con sus
parámetros y pide generar y ejecutar el proceso de tiempo real. Después se
conecta a él con QRtaiLAB y, en los experimentos del servo, puede abrir la
cámara (p. 62 y 63). Hay cinco experimentos:

| Experimento | Qué hace el estudiante |
|---|---|
| Modelado del motor | aplica un escalón o una senoidal al servo para modelarlo |
| Control PID de velocidad | fija Kp, Ki y Kd y aplica un escalón en lazo cerrado |
| Control PID de posición | lo mismo, con un integrador por software que convierte la velocidad en posición |
| Modelado del filtro | aplica una suma de senoidales y un escalón, para ver la respuesta en frecuencia o la dinámica de cuarto orden |
| Control PID del filtro | usa el filtro como planta de un lazo cerrado con PID |

## Medición de la velocidad con el codificador

Scilab no tenía un bloque para medir frecuencia, así que la tesis diseñó uno
(sección 4.3.2.4.1, p. 63 a 66). Todos sus bloques corren a 30 µs. Un
contador suma los flancos de subida del canal A, detectados con un registro de
dos muestras, y una señal de 100 Hz lo reinicia y publica la última cuenta. Con
el servo entre 250 Hz y 4591 Hz, la cuenta en 10 ms va de 2 a 50 según la
tesis; dividida entre 5 da el rango de ±10 V.

El sentido de giro sale de un flip-flop D hecho por software, con A como dato y B
como reloj: si B va atrasada el giro es horario y el flip-flop entrega 1. En
el diagrama es un flip-flop JK configurado como D, con una nota sobre un error
de Scilab al compilar el bloque. Como el sentido se vuelve ruidoso a alta velocidad, un filtro solo acepta
un cambio cuando la muestra actual repite la anterior. La lectura final es la
cuenta dividida entre 5 o entre −5 según el sentido.

### Anexo B: los bloques `toto` y `coto`

El anexo B (p. 96 y 97) trae el código C de dos bloques de este diseño. `toto`
cuenta flancos del canal A y, en cada flanco de la señal de reinicio, pone el
contador en cero y publica la cuenta anterior. `coto` convierte la cuenta en
velocidad con el signo del flip-flop y, en caso de ambigüedad, repite la salida
anterior.

Los dos están transcritos en
[`firmware/legacy/anexo-b/`](../../firmware/legacy/anexo-b/), que compila con un
encabezado de Scicos mínimo. La versión impresa de `toto` no compila por un error
en el comentario, que se describe en
[actualizacion-2026.md](actualizacion-2026.md#erratas-y-discrepancias-de-la-tesis).
La lógica se reimplementó en
[`decodificador_tesis.h`](../../firmware/lib/labcore/src/decodificador_tesis.h)
y las pruebas del firmware la comparan con los bloques del anexo bit a bit.

## Diagramas de cada experimento

Los tres experimentos del servosistema comparten el decodificador (p. 63 a 68). El
modelado del servo saca la entrada por la salida analógica 0 y lee A y B por las
líneas digitales 0 y 1. El control de velocidad agrega la realimentación y el
PID, y el de posición agrega además el integrador. El modelado del filtro suma
tres senoidales y un escalón, los saca por la salida analógica 1, lee la
respuesta por la entrada analógica 0 y enciende el relé con 5 V en la línea
digital 3. El control del filtro agrega la realimentación y el PID.

### Laboratorio virtual emulado

Corre en el equipo 4, con los mismos diagramas de Scicos y RTAI pero con los
modelos del capítulo 3 en lugar de la planta (p. 69 a 73). Un bloque en C
representa la saturación del servo y el efecto del freno (figura 58), y el
filtro lleva una saturación de ±10 V, el rango de la tarjeta.

### Laboratorio virtual simulado con XMLLab

XMLLab es un complemento que sirve Scilab por la web (p. 73 a 76). Cada
simulación es un archivo XML con secciones de parámetros, un script de Scilab que
hace los cálculos y la configuración de las gráficas (tabla 13). El script
comparte variables con XMLLab y calcula la respuesta del servo o del filtro, en
lazo abierto o con PID. Para el lazo cerrado del filtro hubo que subir la pila de
Scilab de 5 MB a 50 MB y usar una aproximación de tercer orden del Butterworth,
porque XMLLab fallaba con la de cuarto orden realimentada; la tesis no da los
coeficientes de esa aproximación.

## Red

| Tabla 14 (p. 77), aplicación | Puerto |
|---|---|
| RTAI NETRPC, que usa QRtaiLAB | 5001 UDP |
| Apache | 80 TCP |
| XMLLab | 80 TCP, por el módulo SUEXEC de Apache |
| Motion, servidor de la cámara | 8081, configurable |

## Los demás anexos

El anexo C (p. 98 a 101) recoge apuntes para instalar RTAI, COMEDI y XMLLab en
Ubuntu 9.04: bajar más de 300 MB de paquetes, no actualizar el sistema, usar
COMEDI desde el repositorio de desarrollo, y compilar el núcleo sin
administración de energía, sin forzar la expropiación y con el procesador Core
Duo o Xeon, que deja 4 de los 8 núcleos pero estable. El anexo D (p. 102 a 113)
son los manuales del estudiante, del profesor y del administrador, con QRtaiLAB.
Un segundo anexo D (p. 114) propone equipos para un laboratorio nuevo, cotizados
en abril de 2010 (tabla 20): un servomotor NEMA 34 de Applied Motion por US$ 860,
su driver BLuDC4 por US$ 450 y la tarjeta NI-PCI 6229 por US$ 1655, que suman
US$ 2965 sin cámaras; una cámara IP Panasonic WV-NF284 costaba US$ 650 y una
web Genius Eye 110, US$ 35. El anexo E (p. 115) propone llevar el Laboratorio
de Automática a RTAI Knoppix con RTAI 3.6, compatible con JRtaiLAB, sobre los
servos y tarjetas que ya existían.

## Qué reemplaza el repositorio

La versión de 2026 no usa nada de esta pila. El lazo a 30 µs corre en un ESP32 ([`firmware/src/main_esp32.cpp`](../../firmware/src/main_esp32.cpp)),
el decodificador y el PID están en [`firmware/lib/labcore/`](../../firmware/lib/labcore/),
y el laboratorio virtual es una página web ([`web/`](../../web/)) que ejecuta el
mismo código C++ compilado a WebAssembly. El detalle está en
[actualizacion-2026.md](actualizacion-2026.md).
