# Anexo B de la tesis de 2010: bloques C de Scicos

Transcripción del anexo B (páginas 96 y 97) del trabajo de grado. El texto
extraído del PDF está en `texto-extraido-tg2010.txt`.

| Archivo | Qué es |
|---|---|
| `toto_impreso.c` | Bloque `toto` tal como salió impreso. No compila: el comentario de cabecera termina con `/*` en lugar de `*/` (línea 14) |
| `toto.c` | El mismo código con ese único carácter corregido |
| `coto.c` | Bloque `coto` tal como salió impreso; compila sin cambios |
| `stub/scicos/scicos_block4.h` | `scicos_block` y las macros `GetRealInPortPtrs` y `GetRealOutPortPtrs`, lo mínimo para compilar fuera de Scilab |
| `prueba_minima.c` | Tres flancos y un reset por `toto`, y la conversión de `coto` |

`make` compila los dos bloques y corre la prueba mínima; `make impreso`
muestra el error de la versión impresa.

## Lo que el código dice y el texto no

- Los comentarios de `toto` hablan de una referencia de 1 Hz; la sección
  4.3.2.4.1 y la figura 50 usan 100 Hz, que es lo que da cuentas entre 2 y
  50 y la escala de ±10 V. La implementación nueva usa 100 Hz.
- `coto` tiene comentada la condición `if(u[3]==u[0] || u[2] != -u[1])`.
  El filtro de sentido que describe el paso 6 del algoritmo no está en estos
  dos bloques; debía estar en el diagrama de la figura 49, que no se
  conserva. `lab::FiltroSentido` es una lectura de ese paso y va apagado por
  defecto.
- La rama de ambigüedad de `coto` (salida anterior) solo se activa si el FFD
  entrega algo distinto de 0 y 1.
- El orden de los bloques dentro de cada periodo (registro sobre A, `toto`,
  FFD, `coto`, con las salidas realimentadas por un retardo) se reconstruyó a
  partir de los comentarios de las entradas `u[]`, porque las figuras 49 a 51
  no salieron en el texto extraído.

La equivalencia con `lab::DecodificadorTesis` se prueba en
`test/test_equivalencia`, que compila estos mismos archivos.
