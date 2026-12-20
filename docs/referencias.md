# Referencias recientes sobre laboratorios remotos

La bibliografía de la tesis llega hasta 2010. Esta página reúne 17 trabajos,
casi todos posteriores, que ayudan a decidir cómo usar el laboratorio en un curso. Se
buscaron con Scite el 20 de diciembre de 2026, sin retractaciones registradas, y los
datos de cada ficha se cotejaron con Crossref. Se leyeron los resúmenes y no los
textos completos; de Olsson y otros (1998) solo se vio la ficha.

## Qué dicen y qué cambia en este laboratorio

**Aprendizaje.** Un metaanálisis en ingeniería encuentra un efecto medio favorable a los
laboratorios virtuales (g de Hedges = 0,686; intervalo del 95 %, de 0,414 a 0,959), y
concluye que no reemplazan del todo la práctica presencial [1]. Dos revisiones reportan resultados
comparables a los presenciales, una en cursos de ciencias [2] y otra en secundaria [3];
la primera advierte que falta evidencia sobre habilidades procedimentales. En un
curso con laboratorio remoto y virtual, la retroalimentación audiovisual influyó en
los resultados del modo remoto [4]. El banco de este repositorio no tiene cámara,
porque la planta es simulada.

**Motores y turnos.** El referente más cercano es el de Reid y otros [5]: unos 250
estudiantes, doce discos con motor DC y sesiones exclusivas de hasta 90 minutos. Irmak
y otros [6] describen un motor DC con servidor web y Cuero Ortega [7] uno con MQTT y
video. Casi todas las evaluaciones de este grupo son encuestas de satisfacción. Un
piloto que mida aprendizaje, con una prueba antes y otra después, daría un dato que
esos trabajos no traen. Lowe [8] estudia cómo combinar reservas y colas; aquí solo hay
turnos por orden de llegada.

**Red y retardo.** Hay laboratorios con motores sobre internet de las cosas y nube [9]
y con mensajes y control de flujo [10]. Cuando el lazo se cierra por la red, el retardo
aleatorio entra en el análisis de estabilidad [11]. Aquí el lazo corre en el banco y la
red lleva órdenes y muestras. En la búsqueda no apareció un estudio que mida ese caso en
un laboratorio educativo.

**Simulación y equipo.** Valera y otros [12] ya combinaban en 2005 un proceso virtual y
uno remoto. Trabajos más recientes proponen gemelos digitales para unir los tres modos [13]
y equipos de bajo costo para la casa [14]. El banco virtual es una simulación con el
firmware del laboratorio; no está sincronizado con un motor, así que no es un gemelo
digital.

**Seguridad.** Uckelmann y otros [15] dan una guía de riesgos informáticos y físicos para
laboratorios compartidos entre instituciones.

**Control.** Para fricción y su compensación, Olsson y otros [16]. Para la
saturación del actuador, Tarbouriech y Turner [17]. Sirven de apoyo a las órdenes `ZM` y
`AW` del banco.

## Lista

1. Li, J. y Liang, W. (2024). Effectiveness of virtual laboratory in engineering education: A meta-analysis. *PLOS ONE*, 19(12), e0316269. <https://doi.org/10.1371/journal.pone.0316269>
2. Faulconer, E. K. y Gruss, A. B. (2018). A review to weigh the pros and cons of online, remote, and distance science laboratory experiences. *The International Review of Research in Open and Distributed Learning*, 19(2). <https://doi.org/10.19173/irrodl.v19i2.3386>
3. Fadda, D., Salis, C. y Vivanet, G. (2022). About the efficacy of virtual and remote laboratories in STEM education in secondary school: A second-order systematic review. *Journal of Educational, Cultural and Psychological Studies*, 26. <https://doi.org/10.7358/ecps-2022-026-fadd>
4. Lindsay, E. y Good, M. (2009). The impact of audiovisual feedback on the learning outcomes of a remote and virtual laboratory class. *IEEE Transactions on Education*, 52(4), 491-502. <https://doi.org/10.1109/te.2008.930510>
5. Reid, D. P., Burridge, J., Lowe, D. B. y Drysdale, T. D. (2022). Open-source remote laboratory experiments for controls engineering education. *International Journal of Mechanical Engineering Education*, 50(4), 828-848. <https://doi.org/10.1177/03064190221081451>
6. Irmak, E., Bayindir, R., Colak, I. y Soysal, M. (2011). A remote laboratory experiment for 4-quadrant control of a DC motor. *Computer Applications in Engineering Education*, 19(4), 747-758. <https://doi.org/10.1002/cae.20361>
7. Cuero Ortega, J. D. (2023). Control engineering remote lab: Design and hands on practice with a DC motor speed controller. *Encuentro Internacional de Educación en Ingeniería*, 1-8. <https://doi.org/10.26507/paper.3333>
8. Lowe, D. (2013). Integrating reservations and queuing in remote laboratory scheduling. *IEEE Transactions on Learning Technologies*, 6(1), 73-84. <https://doi.org/10.1109/tlt.2013.5>
9. Guerrero-Osuna, H. A. y otros (2024). Developing a cloud and IoT-integrated remote laboratory to enhance Education 4.0: An approach for FPGA-based motor control. *Applied Sciences*, 14(22), 10115. <https://doi.org/10.3390/app142210115>
10. Maiti, A., Kist, A. A. y Maxwell, A. D. (2014). Real-time remote access laboratory with distributed and modular design. *IEEE Transactions on Industrial Electronics*. <https://doi.org/10.1109/tie.2014.2374572>
11. Chen, C.-C., Hirche, S. y Buss, M. (2008). Stability, stabilization and experiments for networked control systems with random time delay. *2008 American Control Conference*, 1552-1557. <https://doi.org/10.1109/acc.2008.4586712>
12. Valera, A., Díez, J. L., Vallés, M. y Albertos, P. (2005). Virtual and remote control laboratory development. *IEEE Control Systems*, 25(1), 35-39. <https://doi.org/10.1109/mcs.2005.1388798>
13. Alsaleh, S., Tepljakov, A., Kose, A., Belikov, J. y Petlenkov, E. (2022). ReImagine Lab: Bridging the gap between hands-on, virtual and remote control engineering laboratories using digital twins and extended reality. *IEEE Access*, 10, 89924-89943. <https://doi.org/10.1109/access.2022.3199371>
14. Sotelo, D. y otros (2022). Lab-Tec@Home: A cost-effective kit for online control engineering education. *Electronics*, 11(6), 907. <https://doi.org/10.3390/electronics11060907>
15. Uckelmann, D. y otros (2021). Guideline to safety and security in federated remote labs. *International Journal of Online and Biomedical Engineering*, 17(04), 39-62. <https://doi.org/10.3991/ijoe.v17i04.18937>
16. Olsson, H., Åström, K. J., Canudas de Wit, C., Gäfvert, M. y Lischinsky, P. (1998). Friction models and friction compensation. *European Journal of Control*, 4(3), 176-195. [https://doi.org/10.1016/s0947-3580(98)70113-x](https://doi.org/10.1016/s0947-3580%2898%2970113-x)
17. Tarbouriech, S. y Turner, M. (2009). Anti-windup design: An overview of some recent advances and open problems. *IET Control Theory & Applications*, 3(1), 1-19. <https://doi.org/10.1049/iet-cta:20070435>
