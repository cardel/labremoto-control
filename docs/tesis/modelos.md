# Identificación y modelos

Las secciones 3.2.1.6 y 3.2.2 de la tesis (p. 35 a 43) miden el servosistema y
el filtro y proponen sus modelos. Cada ecuación lleva aquí su página y el lugar
del código que la usa. Las
cifras derivadas (polos, ceros, ganancias, frecuencias de cada etapa) no están en
la tesis; las calcula el repositorio y se indican como tales.

## Escala de la velocidad

La tesis expresa la velocidad del servo en voltios. El software cuenta los
flancos del canal A del codificador durante 10 ms (refresco de 100 Hz) y divide
la cuenta entre 5 (p. 63), así que un voltio equivale a 500 Hz en el canal A y la
lectura avanza en saltos de 0,2 V. En el código son `VOLTIOS_POR_HZ` y
`velocidad_medida()` de [`modelos.py`](../../src/labremoto/modelos.py).

## Zona muerta, rango lineal y saturación

La tabla 4 (p. 35) da la frecuencia del canal A para entradas de −2 V a 2 V.

| Entrada (V) | Frecuencia (Hz) | Entrada (V) | Frecuencia (Hz) |
|---|---|---|---|
| 0 | 0,0 | −0,1 | 237,6 |
| 0,1 | 250,0 | −0,2 | 431,0 |
| 0,2 | 506,6 | −0,3 | 762,2 |
| 0,3 | 811,7 | −0,4 | 1016,3 |
| 0,4 | 1000,0 | −0,5 | 1231,5 |
| 0,5 | 1288,7 | −0,6 | 1450,1 |
| 0,6 | 1524,4 | −0,7 | 1785,7 |
| 0,7 | 1736,1 | −0,8 | 2088,6 |
| 0,8 | 1965,4 | −0,9 | 2224,2 |
| 0,9 | 2177,7 | −1 | 2530,4 |
| 1 | 2340,8 | −1,1 | 2741,2 |
| 1,1 | 2777,8 | −1,2 | 2893,5 |
| 1,2 | 3034,0 | −1,3 | 3272,3 |
| 1,3 | 3360,2 | −1,4 | 3462,6 |
| 1,4 | 3531,1 | −1,5 | 3834,4 |
| 1,5 | 3787,9 | −1,6 | 4032,3 |
| 1,6 | 4019,3 | −1,7 | 4273,5 |
| 1,7 | 4266,2 | −1,8 | 4464,3 |
| 1,8 | 4340,3 | −1,9 | 4591,4 |
| 1,9 | 4340,3 | −2 | 4591,4 |
| 2 | 4340,3 | | |

Entre −0,1 V y 0,1 V la inercia impide que el motor arranque, y la tesis lo
trata como zona muerta (p. 35). El rango lineal va de 0,1 V a 1,7 V (p. 36). La
frecuencia deja de crecer en 1,8 V hacia arriba y en −1,9 V hacia abajo; el
código toma esos dos valores como saturación de la entrada. La pendiente de la
tabla, calculada en el repositorio, es de 5,02 V de velocidad por voltio de
entrada. Las constantes son `ZONA_MUERTA_V`, `RANGO_LINEAL_V` y
`SATURACION_ENTRADA_V` de [`modelos.py`](../../src/labremoto/modelos.py), y la
tabla completa está en [`datos_tesis.py`](../../src/labremoto/datos_tesis.py).
La figura [`estatica_y_disturbio.png`](../../figuras/estatica_y_disturbio.png)
compara la tabla con la estática del modelo, en lugar de las figuras 25 y 26.

## Función de transferencia del servo, ecuación (7)

Para identificar el servo, la tesis aplicó un escalón de 1 V con un segundo de
retardo, registró 5 s de velocidad con QRtaiLAB y ajustó un modelo con la
herramienta IDENT de MATLAB, usada con una licencia académica de la universidad
(p. 36). El resultado fue un modelo de tercer orden con dos ceros (p. 37):

$$
G(s) = \frac{6.027\times10^{-15}\,s^{2} - 68.42\,s + 916.1}{s^{3} + 6.187\,s^{2} + 50.33\,s + 188.9}
\qquad (7)
$$

El exponente −15 y el signo menos del término en $s$ se leyeron en la imagen de
la p. 37, porque el texto extraído del PDF los pierde. La figura 27 superpone la
medida y el modelo: el pico, leído a ojo, está cerca de 6,5 V unos 0,8 s
después del escalón y el valor final cerca de 4,9 V.

Con los coeficientes impresos, el repositorio calcula una ganancia en continua
de 916,1 / 188,9 = 4,85, polos en −4,44 y −0,875 ± 6,47j rad/s, y un cero en
+13,39 rad/s, en el semiplano derecho. El segundo cero, que aporta el término de
$s^2$, queda cerca de 1,1 × 10¹⁶ rad/s y no influye. El cero positivo es el
origen del modelo físico con retardo descrito en
[actualizacion-2026.md](actualizacion-2026.md#el-motor-con-freno).

En el código: `SERVO_NUM`, `SERVO_DEN` y `servo_velocidad()` en
[`modelos.py`](../../src/labremoto/modelos.py); la posición es la misma función
con un integrador, `servo_posicion()`. La figura
[`escalon_servo.png`](../../figuras/escalon_servo.png) reemplaza a la figura 27.

## Respuesta en frecuencia del servo, tabla 5

Con una entrada senoidal de 1 V pico a pico, la tesis midió la tensión de
velocidad en estado estable para cada frecuencia (tabla 5, p. 38).

| Frecuencia | Voltaje (V) | Frecuencia | Voltaje (V) |
|---|---|---|---|
| 0,1 | 5 | 2,3 | 0,6 |
| 0,2 | 5 | 2,4 | 0,4 |
| 0,3 | 5 | 2,5 | 0,4 |
| 0,4 | 4,8 | 2,6 | 0,4 |
| 0,5 | 5,2 | 2,7 | 0,4 |
| 0,6 | 5 | 2,8 | 0,4 |
| 0,7 | 5,4 | 2,9 | 0,4 |
| 0,8 | 6,4 | 3 | 0,4 |
| 0,9 | 9,8 | 3,1 | 0,2 |
| 1 | 11 | 3,2 | 0,2 |
| 1,1 | 6,4 | 3,3 | 0,2 |
| 1,2 | 4,2 | 3,4 | 0,2 |
| 1,3 | 2,8 | 3,5 | 0,2 |
| 1,4 | 2,2 | 3,6 | 0,2 |
| 1,5 | 1,8 | 3,7 | 0,2 |
| 1,6 | 1,4 | 3,8 | 0,2 |
| 1,7 | 1,2 | 3,9 | 0,2 |
| 1,8 | 1 | 4 | 0,2 |
| 1,9 | 1 | 4,1 | 0,1 |
| 2 | 0,8 | 4,2 | 0,1 |
| 2,1 | 0,8 | 4,5 | 0 |
| 2,2 | 0,6 | | |

El encabezado impreso dice rad/s, pero la columna está en hercios: el máximo de
$|G(j\omega)|$ en la ec. (7) es 11,55 y cae en 1,01 Hz, y la tabla tiene su
máximo de 11 V en 1. El repositorio lee la columna en Hz. Según la tesis, el diagrama de Bode de
la ec. (7) (figura 29) y la medida (figura 28) son parecidos (p. 39). La figura
[`bode_servo.png`](../../figuras/bode_servo.png) pone los dos en la misma
gráfica; la comparación fila por fila está en
[`tests/test_modelos.py`](../../tests/test_modelos.py).

## Efecto del freno, ecuaciones (8) y (9)

Sin instrumentos para medir corriente de armadura, campo ni corrientes
parásitas, la tesis hizo un modelo simple del freno: la velocidad máxima que
alcanza el motor en cada posición (p. 39 y 40).

| Freno, Vin > 0 | Máx. salida (V) | Freno, Vin < 0 | Máx. salida (V) |
|---|---|---|---|
| 1 | 6,27 | 1 | −7,45 |
| 2 | 3,4 | 2 | −3,9 |
| 3 | 2,17 | 3 | −2,4 |
| 4 | 1,5 | 4 | −1,59 |
| 5 | 1,26 | 5 | −1,18 |
| 6 | 0,94 | 6 | −0,84 |
| 7 | 0,9 | 7 | −0,75 |
| 8 | 0,68 | 8 | −0,68 |
| 9 | 0,52 | 9 | −0,52 |
| 10 | 0,45 | 10 | −0,46 |

La tabla es la 6 de la p. 40. El ajuste que la tesis propone es

$$
V_{\max}(x) = a \cdot 7.09\, x^{-1.13} \qquad (8)
$$

$$
a = \begin{cases} 1 & \text{si } V_{in} \ge 0 \\ -1 & \text{si } V_{in} < 0 \end{cases} \qquad (9)
$$

donde $x$ es la posición del freno y $V_{in}$ la entrada al servo. El repositorio
mide un error de hasta 17 % entre la ec. (8) y las filas de la tabla. En el
código es `velocidad_maxima_disturbio()` de
[`modelos.py`](../../src/labremoto/modelos.py), y el modelo físico del motor
calibra su freno para que la velocidad final siga esta ecuación
(`coeficiente_freno()` en [`motor.py`](../../src/labremoto/motor.py)). Las
figuras 30 y 31 corresponden al panel derecho de
[`estatica_y_disturbio.png`](../../figuras/estatica_y_disturbio.png) y a
[`motor_freno.png`](../../figuras/motor_freno.png).

## Filtro: componentes y ecuación (10)

El filtro son dos etapas Sallen-Key de ganancia unitaria (figura 32, p. 41). Con
$C_1$ en la realimentación y $C_2$ a tierra, cada etapa tiene

$$
H(s) = \frac{1}{R_1 R_2 C_1 C_2\, s^{2} + C_2 (R_1 + R_2)\, s + 1},
\qquad
f_0 = \frac{1}{2\pi\sqrt{R_1 R_2 C_1 C_2}},
\qquad
Q = \frac{\sqrt{R_1 R_2 C_1 C_2}}{C_2 (R_1 + R_2)}.
$$

Con los valores de la figura 32 (listados en [hardware.md](hardware.md#filtro-analógico)),
el repositorio obtiene $f_0$ = 1991,6 Hz y $Q$ = 1,309 en la primera etapa, y
$f_0$ = 1986,6 Hz y $Q$ = 0,541 en la segunda. Son los valores de un
Butterworth de cuarto orden en 2 kHz, el diseño que declara la p. 41.

La tesis da además este modelo del filtro (p. 42):

$$
G(s) = \frac{4.082\times10^{-33}}{4.082\times10^{-33} + 2.470\times10^{-36}\,s + 5.230\times10^{-40}\,s^{2} + 4.567\times10^{-44}\,s^{3} + 1.400\times10^{-48}\,s^{4}}
\qquad (10)
$$

La ec. (10) no corresponde a los componentes ni a la tabla 7: tiene cuatro polos
reales y vale 0,64 en 500 Hz, donde la medida da 0,99. El código usa los
componentes (`filtro_componentes()` y `etapa_sallen_key()` en
[`modelos.py`](../../src/labremoto/modelos.py)) y conserva la ecuación impresa
como `filtro_ec10()` para comparar. El análisis está en
[actualizacion-2026.md](actualizacion-2026.md#erratas-y-discrepancias-de-la-tesis).

## Respuesta medida del filtro, tabla 7

Con una senoidal de 1 Vpp a la entrada, la tesis midió el voltaje pico a pico de
salida (tabla 7, p. 43).

| Frecuencia (Hz) | Vpp salida | Frecuencia (Hz) | Vpp salida |
|---|---|---|---|
| 0,1 | 1 | 750 | 0,97 |
| 0,5 | 1 | 800 | 0,94 |
| 1 | 1 | 1000 | 0,95 |
| 1,5 | 1 | 1500 | 0,93 |
| 2 | 1 | 1800 | 0,85 |
| 5 | 1 | 2000 | 0,8 |
| 10 | 1 | 2200 | 0,75 |
| 15 | 1 | 2500 | 0,7 |
| 20 | 1 | 2700 | 0,65 |
| 50 | 1 | 3000 | 0,5 |
| 100 | 1 | 3300 | 0,11 |
| 150 | 1 | 3500 | 0,1 |
| 200 | 1 | 4000 | 0,1 |
| 300 | 1 | 4500 | 0,1 |
| 500 | 0,99 | 5000 | 0,09 |

Hasta 1800 Hz el modelo de los componentes queda a menos de 0,06 de la medida.
Desde 2 kHz la medida se aparta de cualquier Butterworth de orden 4; las causas
probables están en [actualizacion-2026.md](actualizacion-2026.md). La figura
[`bode_filtro.png`](../../figuras/bode_filtro.png) compara la tabla con los dos
modelos y reemplaza a las figuras 33 y 35.

## El PI de la tesis

Para comparar el laboratorio real con los virtuales, la tesis usa un PI en el
lazo de velocidad con $K_p = 0.03$, $K_i = 0.25$ y $K_d = 0$, ante un escalón de
1 V (p. 82). Está en `PID_VELOCIDAD_TESIS` de
[`datos_tesis.py`](../../src/labremoto/datos_tesis.py), y la forma del
controlador en [`pid.py`](../../src/labremoto/pid.py). Los resultados están en
[experimentos-y-resultados.md](experimentos-y-resultados.md).
