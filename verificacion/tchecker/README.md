# Verificación temporal del ESP32 con TChecker

Los modelos de `../uppaal/` traducidos al formato de
[TChecker](https://github.com/ticktac-project/tchecker), con las mismas
constantes (unidad 0.1 us, supuestos de tiempo en `../uppaal/README.md`).
TChecker es libre y no pide licencia, así que estos modelos sí se verificaron.

```bash
./verificar.sh            # todo, unos 60 s; deja salida-tchecker.txt y trazas/
./verificar.sh --rapido   # sin las búsquedas por bisección
```

`generar.py` escribe un modelo por escenario en `modelos/` y corre
`tck-reach -a covreach` sobre cada estado de error. Cuando el error es
alcanzable guarda la ejecución concreta que llega a él en `trazas/`
(formato dot de TChecker, con el valor de cada reloj y variable por paso).
Se versionan las trazas de los escenarios reales (88 KB); las de las
pruebas de cordura quedan en `.gitignore` y `verificar.sh` las regenera.

## Diferencias con el modelo de UPPAAL

- TChecker no tiene cronómetros, y UPPAAL suspende la tarea de control con
  `w' == 0` mientras corre la ISR. Aquí un contador `k` de ISR atendidas en el
  paso corre el presupuesto de la tarea. Hay dos variantes. En `sobre` la ISR
  dura entre `C_ENC_MIN` y `C_ENC` y el presupuesto se corre entre
  `k*C_ENC_MIN` y `k*C_ENC`: contiene todas las ejecuciones del modelo con
  cronómetro (con el cambio del punto siguiente), así que un error no alcanzable en `sobre` tampoco lo es allá. En
  `bajo` la ISR dura exactamente `C_ENC`: es un subconjunto exacto, así que un
  error alcanzable en `bajo` también lo es allá.
- Si un periodo se libera mientras corre la ISR, la tarea espera a que esta
  termine para empezar (`Retrasada`). En el modelo de UPPAAL empezaba a correr
  durante la ISR.
- Las variables de error se observan con un proceso `Obs` que pasa a un
  estado etiquetado `vencido`, `perdido` o `desborde`.
- Se agregó el modo `pcnt`: el contador de pulsos del ESP32 cuenta los flancos
  en hardware, sin ISR, y la tarea lo lee y lo limpia al muestrear. Solo
  representa el desborde del contador de 16 bits; no representa el filtro de
  pulsos del periférico ni su frecuencia máxima de entrada.

## Resultados (17 de diciembre de 2026)

Con `C_CTRL` de 11 us, que cubre el paso con el motor. Con los 10 us anteriores los
veredictos eran los mismos.

| Escenario | Plazo del PID | Pulsos | Desborde serie |
|---|---|---|---|
| Tesis, 4591.4 Hz (tabla 4) | cumple | sin pérdida | |
| Tesis, 102.4 kHz | cumple | se pierden | |
| ISR por flanco, 4591.4 Hz (sobre y bajo) | cumple | sin pérdida | |
| ISR por flanco, 102.4 kHz (sobre y bajo) | se vence | se pierden | |
| PCNT, 4591.4 Hz | cumple | sin pérdida | |
| PCNT, 102.4 kHz | cumple | sin pérdida | |
| Serie, muestra cada 10 ms a 115200 baudios | | | no |
| Serie, muestra cada 1 ms a 115200 baudios | | | sí |
| Serie, muestra cada 1 ms a 921600 baudios | | | no |

Con ISR a 102.4 kHz el plazo también se vence en ejecuciones sin ningún pulso
perdido: flancos separados justo lo que dura la ISR dejan a la tarea sin CPU.

Pruebas de cordura, todas con el error alcanzable: paso de control de 40 us
(mayor que Ts) vence el plazo; ISR de 60 us a 4591.4 Hz pierde pulsos;
formatear una línea en 7 ms con muestras cada 10 ms desborda la cola.

Búsquedas por bisección (0.1 us), con `C_CTRL` de 11 us: el peor tiempo de
respuesta del paso es 120 con el método de la tesis y con PCNT, y 150 con ISR a
4591.4 Hz. Con PCNT, `../rta.py` da 130 porque suma 1 us de `C_PCNT` (leer el
contador); este modelo no tiene esa lectura. El mayor
`C_CTRL` sin vencer el plazo es 289 con el método de la tesis y 259 con ISR a
4591.4 Hz; el cálculo analítico de `../uppaal/` da 290 y 260 porque no cuenta
el caso en que el paso termina en el mismo instante en que se libera el
siguiente.

## TChecker

Versión `v0.8-71-gd711ace` (commit `d711ace9ff754d8d952f5d491a31591115300c7f`,
9 de diciembre de 2025), compilada en `~/herramientas/tchecker` sin permisos de
administrador. Pide cmake, bison, flex y un compilador de C++17, que ya estaban;
Boost se usa solo por sus cabeceras, así que basta con descomprimirlo. Catch2
y Doxygen no hacen falta (sin ellos se omiten las pruebas unitarias y la
documentación).

```bash
mkdir -p ~/herramientas/boost-dl && cd ~/herramientas/boost-dl
curl -LO https://archives.boost.io/release/1.87.0/source/boost_1_87_0.tar.bz2
tar xjf boost_1_87_0.tar.bz2
cd ~/herramientas && git clone https://github.com/ticktac-project/tchecker
cd tchecker && mkdir build && cd build
cmake .. -DCMAKE_BUILD_TYPE=Release \
  -DBOOST_ROOT=$HOME/herramientas/boost-dl/boost_1_87_0 -DBoost_NO_SYSTEM_PATHS=ON
make -j8 tck-reach tck-syntax tck-simulate
```

`verificar.sh` busca `tck-reach` en `$TCHECKER/build/src/` (por defecto
`~/herramientas/tchecker`). Dos trampas del formato: una arista sobre un evento
de sincronización débil (`P@e?`) no admite guarda, y un evento que no aparece
en ninguna línea `sync` es asíncrono aunque el proceso que lo espera no tenga
con quién sincronizar.
