# Contexto del proyecto

Los capítulos 1 y 2 de la tesis (p. 1 a 28) plantean el problema y revisan los
antecedentes, entre ellos la plataforma PERI a la que se integra el prototipo.

## El problema

El Laboratorio de Automática de la Escuela de Ingeniería Eléctrica y Electrónica
tenía mucho uso y equipos desgastados. Años de prácticas y la inexperiencia de
los estudiantes con los procedimientos obligaban a reparar y reemplazar equipos
antes de tiempo. Además producían resultados inesperados en las prácticas, que
según la tesis restaban motivación en el curso de fundamentos de control (p. 2). El
laboratorio, además, solo se podía usar en el horario en que la universidad
estaba abierta (p. 1).

La tesis identifica tres obstáculos para un laboratorio remoto en ese contexto
(p. 2):

1. Las propuestas anteriores, de trabajos de grado y tesis de maestría, eran
   costosas de construir e instalar para el presupuesto de la universidad, aunque
   los equipos ya existían y el trabajo pendiente era sobre todo de software y
   conectividad.
2. Lo usual era construirlas con MATLAB o LabVIEW, que piden una licencia por
   equipo y cobran las actualizaciones.
3. Los laboratorios remotos eran difíciles de replicar por su complejidad y por
   la poca documentación sobre cómo se construyeron.

La respuesta es un prototipo hecho solo con herramientas de libre distribución,
que se pueda replicar instalando el software, y que se integre a la plataforma
PERI para sumar sus herramientas a las del laboratorio.

## Motivación

La tesis busca que los estudiantes de fundamentos de control experimenten con los
equipos a cualquier hora (p. 4). Lo plantea como primer paso de un objetivo
mayor del GICI: que el Laboratorio de Automática funcione como laboratorio
remoto las 24 horas, con un encargado que solo vigile los equipos. También lo
propone como herramienta para educación a distancia en zonas apartadas del
departamento.

## Laboratorio remoto y laboratorio virtual

La tesis distingue los dos conceptos (p. 11 y 12). Un laboratorio remoto deja
que el usuario opere equipos reales a través de la red y adquiera sus
resultados. Sigue la estructura genérica de [Calvo M., 2008]: dispositivos
físicos que envían y reciben datos, servidores de aplicación (con la planta
virtual, un visor por perfil de usuario y un administrador de ese visor) y
aplicaciones remotas que conectan al usuario con el proceso. Un laboratorio
virtual experimenta sobre modelos matemáticos, sin equipos, y la tesis lo
organiza con el patrón modelo, vista y controlador [Calvo I., 2007].

Para la tesis, la diferencia entre simular y emular es la que separa los dos
componentes virtuales del prototipo (p. 21 y 22). La simulación resuelve el
modelo con algoritmos, sin atarse al reloj. La emulación busca que el modelo
corra aproximadamente en tiempo real, como lo haría el proceso físico, y para
eso pide más cómputo o hardware dedicado.

## Antecedentes

La revisión de las p. 4 a 10 recorre cuatro ámbitos. La tabla resume los
proyectos que cita y el rasgo que la tesis destaca de cada uno.

| Ámbito | Proyecto | Rasgo destacado |
|---|---|---|
| Universidad del Valle | Acceso remoto a los laboratorios de ingeniería sísmica y dinámica estructural [Sandoval, 2008] | experimentos a distancia con resultados inmediatos |
| | Laboratorio virtual sobre una plataforma servo motor [Barreto, 2007] | applet de Java en Windows, cámara IP y paquete de National Instruments |
| | PERI [Escobar, 2007] | emulación de procesos en tiempo real |
| | Laboratorio virtual de dispositivos electrónicos [Ibarra, 2006] | simulación de la física de dispositivos desde la web |
| | SimWeb y PI2 del GICI [Ramos, 2005] | Simulink desde la web con Matlab Web Server; control de procesos hidráulicos y térmicos del Laboratorio de Automática |
| Regional | Laboratorios de acceso remoto, Universidad Tecnológica de Pereira [Pérez, 2007] | circuitos eléctricos con LabVIEW, fácil de instalar |
| | Laboratorio de robótica por RENATA, Univalle y Universidad del Quindío [Laboratorio robótica, 2007] | robots repartidos entre dos universidades, plataforma en Java |
| | Laboratorio virtual en Python, Universidad del Quindío [Sierra, 2008] | PID simulado con código libre en Linux |
| Nacional | Laboratorio remoto de neumática, Universidad Militar Nueva Granada [Ariza, 2008] | cilindros neumáticos desde Java |
| | E-SMART, Universidad Nacional, Bogotá [Jiménez, 2008] | robots de línea con video y entorno virtual, en desarrollo en 2010 |
| | Osiris, Universidad de los Andes [Franky, 1996] | laboratorio virtual en Linux bajo licencia GPL, pionero en software libre |
| | Redes neuronales, Universidad Tecnológica de Bolívar [Vásquez, 2003] | simulaciones con Matlab en un servidor Linux |
| Internacional | Laboratorio a distancia con LabVIEW, Singapur [K.K, 2007] | servomotores en tiempo real; LabVIEW resuelve conexión y núcleo de tiempo real |
| | Laboratorio de la EPFL, Lausana [Lausane, 2010] | servomotores y procesos térmicos en Java, con simulación y video |
| | ServoHis [ServoHis, 2004] | servomecanismos con control por relé, hecho con Easy Java Simulations |
| | LABNET, Universidad Europea de Madrid [Aliane, 2007] | cliente propio, sin navegador ni Java |
| | Laboratorio remoto con ARCS y Simulink [Miele, 2001] | el estudiante trabaja en Simulink como si simulara |
| | Levitación aerodinámica, Carolina del Norte [Jernigan, 2009] | Matlab, xPC Target y video en cursos de pregrado |

La revisión sostiene que la mayoría de estos proyectos depende de LabVIEW, Matlab
o Java en el navegador, y que los que usan software libre (Osiris, el
laboratorio en Python) muestran que se puede prescindir de las licencias. De ahí
la elección de Linux, RTAI y Scilab.

## PERI

La Plataforma de Experimentación Remota en Ingeniería [Escobar, 2007] es el
proyecto más destacado del GICI en este campo (p. 5 y 6). Ofrece un entorno de
tiempo real para emular procesos desde la web, sobre cuatro servidores Dell
(equipos 1 a 4) que en 2010 corrían Knoppix 5 con RTAI 3.4. El equipo 1 aloja la
base de datos de usuarios, cursos y reservas. Las emulaciones se manejaban con
JRtaiLAB, un applet de Java que se conecta a RTAI a través del servidor
RtaiXML.

El mapa de navegación de PERI (figura 44, p. 56) tiene cuatro ramas: información
y documentación, reserva de herramientas, herramientas en Java (sistemas
automáticos de control, procesamiento digital de señales e inteligencia
computacional) y emulaciones. La tesis agrega un grupo nuevo de herramientas
para el laboratorio remoto y virtual y actualiza dos de los servidores; esos cambios se
describen en [software.md](software.md#integración-con-peri).
