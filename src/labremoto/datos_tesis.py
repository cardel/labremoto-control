"""Datos medidos que informa la tesis de 2010, transcritos tal como aparecen.

Las páginas son las impresas al pie de cada hoja del documento (la página del
PDF es la impresa más 14).
"""

from __future__ import annotations

# Tabla 4, p. 35: voltaje de entrada (V) y frecuencia de salida del codificador (Hz).
# La última fila de la columna negativa repite (-0.1, 237.6) en el original; se omite.
TABLA4_POSITIVA: tuple[tuple[float, float], ...] = (
    (0.0, 0.0),
    (0.1, 250.0),
    (0.2, 506.6),
    (0.3, 811.7),
    (0.4, 1000.0),
    (0.5, 1288.7),
    (0.6, 1524.4),
    (0.7, 1736.1),
    (0.8, 1965.4),
    (0.9, 2177.7),
    (1.0, 2340.8),
    (1.1, 2777.8),
    (1.2, 3034.0),
    (1.3, 3360.2),
    (1.4, 3531.1),
    (1.5, 3787.9),
    (1.6, 4019.3),
    (1.7, 4266.2),
    (1.8, 4340.3),
    (1.9, 4340.3),
    (2.0, 4340.3),
)
TABLA4_NEGATIVA: tuple[tuple[float, float], ...] = (
    (-0.1, 237.6),
    (-0.2, 431.0),
    (-0.3, 762.2),
    (-0.4, 1016.3),
    (-0.5, 1231.5),
    (-0.6, 1450.1),
    (-0.7, 1785.7),
    (-0.8, 2088.6),
    (-0.9, 2224.2),
    (-1.0, 2530.4),
    (-1.1, 2741.2),
    (-1.2, 2893.5),
    (-1.3, 3272.3),
    (-1.4, 3462.6),
    (-1.5, 3834.4),
    (-1.6, 4032.3),
    (-1.7, 4273.5),
    (-1.8, 4464.3),
    (-1.9, 4591.4),
    (-2.0, 4591.4),
)

# Tabla 5, p. 38: frecuencia de la senoide de 1 Vpp y voltaje de salida en estado
# estable. El encabezado dice rad/s, pero la figura 29 (p. 39) dibuja el mismo
# pico en 1 Hz y el modelo (7) resuena en 6.47 rad/s = 1.03 Hz: la columna está en Hz.
TABLA5: tuple[tuple[float, float], ...] = (
    (0.1, 5.0),
    (0.2, 5.0),
    (0.3, 5.0),
    (0.4, 4.8),
    (0.5, 5.2),
    (0.6, 5.0),
    (0.7, 5.4),
    (0.8, 6.4),
    (0.9, 9.8),
    (1.0, 11.0),
    (1.1, 6.4),
    (1.2, 4.2),
    (1.3, 2.8),
    (1.4, 2.2),
    (1.5, 1.8),
    (1.6, 1.4),
    (1.7, 1.2),
    (1.8, 1.0),
    (1.9, 1.0),
    (2.0, 0.8),
    (2.1, 0.8),
    (2.2, 0.6),
    (2.3, 0.6),
    (2.4, 0.4),
    (2.5, 0.4),
    (2.6, 0.4),
    (2.7, 0.4),
    (2.8, 0.4),
    (2.9, 0.4),
    (3.0, 0.4),
    (3.1, 0.2),
    (3.2, 0.2),
    (3.3, 0.2),
    (3.4, 0.2),
    (3.5, 0.2),
    (3.6, 0.2),
    (3.7, 0.2),
    (3.8, 0.2),
    (3.9, 0.2),
    (4.0, 0.2),
    (4.1, 0.1),
    (4.2, 0.1),
    (4.5, 0.0),
)

# Tabla 6, p. 40: valor del freno (1 a 10) y máximo voltaje de salida (V).
TABLA6_POSITIVA: tuple[tuple[int, float], ...] = (
    (1, 6.27),
    (2, 3.4),
    (3, 2.17),
    (4, 1.5),
    (5, 1.26),
    (6, 0.94),
    (7, 0.9),
    (8, 0.68),
    (9, 0.52),
    (10, 0.45),
)
TABLA6_NEGATIVA: tuple[tuple[int, float], ...] = (
    (1, -7.45),
    (2, -3.9),
    (3, -2.4),
    (4, -1.59),
    (5, -1.18),
    (6, -0.84),
    (7, -0.75),
    (8, -0.68),
    (9, -0.52),
    (10, -0.46),
)

# Tabla 7, p. 43: frecuencia (Hz) y voltaje pico a pico de salida del filtro con 1 Vpp.
TABLA7: tuple[tuple[float, float], ...] = (
    (0.1, 1.0),
    (0.5, 1.0),
    (1.0, 1.0),
    (1.5, 1.0),
    (2.0, 1.0),
    (5.0, 1.0),
    (10.0, 1.0),
    (15.0, 1.0),
    (20.0, 1.0),
    (50.0, 1.0),
    (100.0, 1.0),
    (150.0, 1.0),
    (200.0, 1.0),
    (300.0, 1.0),
    (500.0, 0.99),
    (750.0, 0.97),
    (800.0, 0.94),
    (1000.0, 0.95),
    (1500.0, 0.93),
    (1800.0, 0.85),
    (2000.0, 0.8),
    (2200.0, 0.75),
    (2500.0, 0.7),
    (2700.0, 0.65),
    (3000.0, 0.5),
    (3300.0, 0.11),
    (3500.0, 0.1),
    (4000.0, 0.1),
    (4500.0, 0.1),
    (5000.0, 0.09),
)

# Primer experimento de la sección 5.4, p. 82: control de velocidad, escalón de 1 V.
PID_VELOCIDAD_TESIS = {"kp": 0.03, "ki": 0.25, "kd": 0.0}

# Lecturas a ojo de las figuras (no son cifras impresas en el texto).
# Figura 27, p. 37: escalón de 1 V al servo; pico cerca de 6.5 V unos 0.7 s
# después del escalón; valor final cerca de 4.9 V.
FIG27_PICO_V = 6.5
FIG27_TIEMPO_PICO_S = 0.7
FIG27_FINAL_V = 4.9
# Figura 73, p. 83: lazo cerrado simulado en XMLLAB con el PI de la p. 82; el
# máximo ronda 1.06 cerca de 2.1 s y la curva queda dentro del 2 % hacia los 4 s.
FIG73_PICO = 1.06
FIG73_TIEMPO_PICO_S = 2.1
FIG73_ESTABLECIMIENTO_S = 4.0
# Figura 72, p. 83: el mismo lazo emulado en RTAI sobre el modelo (7). Primer
# máximo cerca de 0.85 en 0.9 s; luego oscila con periodo cercano a 1 s y
# amplitud que apenas decae (máximos de 1.09 cerca de 2.9 s y 1.06 cerca de 4.9 s).
FIG72_PRIMER_MAXIMO = 0.85
FIG72_TIEMPO_PRIMER_MAXIMO_S = 0.9
FIG72_PERIODO_S = 1.0
FIG72_MAXIMO_FINAL = 1.06
# Figura 71, p. 82: el mismo lazo sobre el servo real. Máximo cercano a 1.4
# unos 1.9 s después del escalón.
FIG71_PICO = 1.4
FIG71_TIEMPO_PICO_S = 1.9
