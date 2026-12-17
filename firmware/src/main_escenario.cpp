// Ejecutable de PC para la prueba de paridad con el WebAssembly de la
// pagina. Corre un escenario con la misma interfaz (lib/labweb/api_lab) y
// escribe las muestras con 17 cifras.
//
// Uso: program kp ki kd ref modo medida ventana_us duracion cada t_dist x_dist
//              modelo pulsos retardo_motor
// Salida: una linea "t r y u v i" por muestra.
#include <stdio.h>
#include <stdlib.h>

#include "api_lab.h"

int main(int argc, char** argv) {
  if (argc != 15) {
    fprintf(stderr,
            "uso: %s kp ki kd ref modo medida ventana_us duracion cada t_dist x_dist"
            " modelo pulsos retardo_motor\n",
            argv[0]);
    return 2;
  }
  lab_reiniciar();
  lab_fijar_ganancias(atof(argv[1]), atof(argv[2]), atof(argv[3]));
  lab_fijar_referencia(atof(argv[4]));
  lab_fijar_modo(atoi(argv[5]));
  lab_fijar_medida(atoi(argv[6]));
  lab_fijar_ventana_us(static_cast<unsigned>(atol(argv[7])));
  lab_fijar_modelo(atoi(argv[12]));
  lab_fijar_pulsos(static_cast<unsigned>(atol(argv[13])));
  lab_fijar_retardo_motor(atoi(argv[14]));
  int n = lab_simular(atof(argv[8]), atoi(argv[9]), atof(argv[10]), atof(argv[11]));
  const double *t = lab_t(), *r = lab_r(), *y = lab_y(), *u = lab_u(), *v = lab_v(), *c = lab_i();
  for (int i = 0; i < n; ++i)
    printf("%.17g %.17g %.17g %.17g %.17g %.17g\n", t[i], r[i], y[i], u[i], v[i], c[i]);
  return 0;
}
