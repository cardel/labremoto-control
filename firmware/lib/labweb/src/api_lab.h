// Interfaz en C del lazo del firmware (lib/labcore) para la pagina web.
// La compila Emscripten a WebAssembly (scripts/compilar_wasm.sh) y la usa
// tambien el ejecutable de PC src/main_escenario.cpp, de modo que la prueba
// de paridad compara el mismo codigo en los dos destinos.
//
// Uso: lab_reiniciar(), las funciones lab_fijar_*, y lab_simular(), que corre
// el lazo con la planta simulada y deja las muestras en cinco arreglos.
#pragma once

#ifdef __cplusplus
extern "C" {
#endif

void lab_reiniciar(void);
void lab_fijar_ganancias(double kp, double ki, double kd);
void lab_fijar_referencia(double ref);
// 0 lazo abierto, 1 velocidad, 2 posicion.
void lab_fijar_modo(int modo);
// 0 contador de flancos de la tesis, 1 cuadratura x4, 2 ideal (salida del modelo).
void lab_fijar_medida(int medida);
// Periodo de la ventana del contador, en microsegundos (10000 = 100 Hz).
void lab_fijar_ventana_us(unsigned us);
void lab_fijar_antisaturacion(int activa);
void lab_fijar_filtro_sentido(int activo);

// Corre `duracion` segundos con Ts = 30 us. Guarda una muestra cada
// `cada` periodos. Si x_dist > 0, el freno entra en t_dist con valor x_dist.
// Devuelve el numero de muestras.
int lab_simular(double duracion, int cada, double t_dist, double x_dist);

// Arreglos de la ultima simulacion: tiempo [s], referencia, salida medida
// (velocidad o posicion), accion de control [V] y velocidad del modelo [V].
const double* lab_t(void);
const double* lab_r(void);
const double* lab_y(void);
const double* lab_u(void);
const double* lab_v(void);
unsigned lab_errores_cuadratura(void);

#ifdef __cplusplus
}
#endif
