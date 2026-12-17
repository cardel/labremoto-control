# La tesis de 2010

Este repositorio parte de un trabajo de grado de Ingeniería Electrónica presentado
en la Universidad del Valle en 2010. El PDF no se publica aquí; en su lugar, los
documentos de esta carpeta resumen el trabajo con las cifras y ecuaciones que
usa el código, y registran las diferencias que aparecieron al rehacerlo en 2026.

| | |
|---|---|
| Título | Diseño y construcción de un prototipo de laboratorio remoto y virtual para educación en fundamentos de control usando herramientas de libre distribución |
| Autor | Carlos Andrés Delgado Saavedra |
| Director | Edinson Franco Mejía, Dr. Ing. |
| Codirector | Ing. Jhon Sandoval |
| Programa | Ingeniería Electrónica, Escuela de Ingeniería Eléctrica y Electrónica, Facultad de Ingeniería, Universidad del Valle |
| Año | 2010 |
| Extensión | 129 páginas |
| Equipos | facilitados por el Grupo de Investigación en Control Industrial (GICI) de la Escuela |

## Resumen

La tesis construye y pone a funcionar un prototipo de laboratorio remoto
y virtual para enseñar fundamentos de control con software libre. El prototipo
se integra a la Plataforma de Experimentación Remota en Ingeniería (PERI) de la
Escuela y ofrece dos plantas: un servosistema educacional con carga resonante y
freno electromagnético, y un filtro Butterworth paso bajo de cuarto orden
construido para el proyecto. Sobre cada planta hay experimentos de modelado,
respuesta en frecuencia y control PID; en el servosistema, el PID controla la
velocidad o la posición.

El trabajo se divide en hardware y software. El hardware reúne los equipos del
laboratorio, la tarjeta de adquisición NI-PCI 6229, una cámara web y los
servidores Dell de PERI. El software corre en Linux con RTAI: los experimentos
se diseñan en Scicos, se compilan como procesos de tiempo real y el estudiante
se conecta a ellos con QRtaiLAB desde una página en PHP. Cada experimento existe
en tres modos: remoto sobre el equipo real, virtual emulado (el modelo
matemático corre en tiempo real en RTAI) y virtual simulado con XMLLab.

En las pruebas, RTAI dejó un retardo esperado de 40 µs por proceso, la red de la
universidad uno de 14 ms en promedio que no cambió el resultado de un
experimento, y los tres modos dieron respuestas parecidas en el control de
velocidad del servo y en el modelado del filtro.

## Objetivos

Los objetivos se transcriben de la sección 1.2 de la tesis (p. 3), sin cambios.

**Objetivo general.** Diseñar, construir y poner en funcionamiento un prototipo
de laboratorio remoto y virtual en fundamentos de control en la Universidad del
Valle, usando herramientas de libre distribución.

**Objetivos específicos.**

1. Diseñar el hardware necesario para la implementación de un prototipo de
   laboratorio remoto, que permita el manejo de los equipos del laboratorio y
   permitir la comunicación a un servidor.
2. Diseñar las herramientas de software que permitan el manejo del equipo de
   laboratorio, la implementación de prácticas educativas en el laboratorio y la
   comunicación con el usuario remoto, las herramientas de software son de libre
   distribución.
3. Diseñar una interfaz que permita remotamente la experimentación en un entorno
   simulado, lo que permite conocer de antemano cual va ser el resultado de una
   práctica específica.
4. Instalar el prototipo del laboratorio remoto en el Laboratorio de Automática
   de la Escuela de Ingeniería Eléctrica y Electrónica (EIEE), integrando los
   diseños de hardware y software.

## Documentos y su relación con el código

| Documento | Capítulos de la tesis | Dónde vive en el repositorio |
|---|---|---|
| [contexto.md](contexto.md) | 1, 2.1, 2.8 y PERI | no tiene código; explica de dónde sale el proyecto |
| [hardware.md](hardware.md) | 3 y anexo A | constantes de [`modelos.py`](../../src/labremoto/modelos.py) y [`motor.py`](../../src/labremoto/motor.py); el [firmware](../../firmware/) reemplaza a la tarjeta NI |
| [modelos.md](modelos.md) | 3.2.1.6 y 3.2.2 | [`modelos.py`](../../src/labremoto/modelos.py), [`datos_tesis.py`](../../src/labremoto/datos_tesis.py), [`motor.py`](../../src/labremoto/motor.py) y sus pruebas en [`tests/`](../../tests/) |
| [software.md](software.md) | 4 y anexos B a E | [`firmware/legacy/anexo-b/`](../../firmware/legacy/anexo-b/) y [`firmware/lib/labcore/`](../../firmware/lib/labcore/) |
| [experimentos-y-resultados.md](experimentos-y-resultados.md) | 5 y 6 | [`tests/test_pid_tesis.py`](../../tests/test_pid_tesis.py) y [`figuras/`](../../figuras/) |
| [actualizacion-2026.md](actualizacion-2026.md) | toda la tesis | [`web/`](../../web/), [`firmware/`](../../firmware/), [`verificacion/`](../../verificacion/) |

## Convenciones

Las páginas citadas son las impresas al pie de la tesis; en el PDF hay que
sumarles 14 (la p. 37 es la página 51 del archivo). El texto y las tablas usan
coma decimal, como la tesis; las ecuaciones conservan el punto con que están
impresas y con que aparecen en el código. Las figuras de la tesis no se
reproducen. Cuando el repositorio tiene una figura equivalente, regenerada con
[`scripts/figuras_tesis.py`](../../scripts/figuras_tesis.py), el documento la
enlaza.
