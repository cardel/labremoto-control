#include <unity.h>
#include "laboratorio.h"
#include "planta.h"

void setUp() {}
void tearDown() {}

// Ganancia en continua b0/a0 = 916.1/188.9. Con 1 V la entrada no satura.
void test_ganancia_continua() {
  lab::ModeloServo m;
  for (int i = 0; i < 300000; ++i) m.paso(1);  // 9 s
  TEST_ASSERT_DOUBLE_WITHIN(2e-3, 916.1 / 188.9, (double)m.salida());
}

void test_zona_muerta() {
  lab::ModeloServo m;
  for (int i = 0; i < 100000; ++i) m.paso((lab::real)0.09);
  TEST_ASSERT_DOUBLE_WITHIN(1e-9, 0.0, (double)m.salida());
}

// Ecuacion 8: con disturbio 2 el tope es 7.09*2^-1.13 = 3.23 V. La entrada
// de 2 V satura en 1.8 V, que sin freno darian 8.7 V.
void test_tope_por_disturbio() {
  lab::ModeloServoConfig c;
  c.disturbio = 2;
  lab::ModeloServo m(c);
  for (int i = 0; i < 300000; ++i) m.paso(2);
  TEST_ASSERT_DOUBLE_WITHIN(1e-3, 7.09 * 0.45691, (double)m.salida());
}

// Lazo cerrado de la tesis (seccion 5.4): Kp = 0.03, Ki = 0.25, escalon de
// 1 V. Con la medida de la tesis la salida llega a 1 V con el error de una
// cuenta (0.2 V) y sin errores de cuadratura.
void test_lazo_cerrado_tesis() {
  const lab::Medida medidas[] = {lab::Medida::Ideal, lab::Medida::Tesis, lab::Medida::Cuadratura};
  for (lab::Medida md : medidas) {
    lab::Laboratorio L;
    lab::ConfigLab c;
    c.medida = md;
    c.ref = 1;
    L.configurar(c);
    L.iniciar();
    lab::real suma = 0;
    int n = 0;
    for (uint64_t k = 0; k < 500000; ++k) {  // 15 s
      L.paso(0, 0);
      if (k > 400000) { suma += L.y(); ++n; }
    }
    TEST_ASSERT_DOUBLE_WITHIN(md == lab::Medida::Ideal ? 0.01 : 0.2, 1.0, (double)(suma / n));
    TEST_ASSERT_EQUAL_UINT32(0, L.erroresCuadratura());
  }
}

// Termino en s negativo (ec. 7, p. 37): cero en s = 916.1/68.42 > 0, asi
// que ante un escalon la velocidad arranca hacia el lado contrario.
void test_fase_no_minima() {
  lab::ModeloServo m;
  double minimo = 0;
  for (int i = 0; i < 3334; ++i) {  // 0.1 s
    m.paso(1);
    if ((double)m.salida() < minimo) minimo = (double)m.salida();
  }
  TEST_ASSERT_TRUE(minimo < -0.01);
}

void test_saturacion_entrada() {
  lab::ModeloServo m;
  TEST_ASSERT_DOUBLE_WITHIN(1e-6, 1.8, (double)m.entradaEfectiva(5));
  TEST_ASSERT_DOUBLE_WITHIN(1e-6, -1.9, (double)m.entradaEfectiva(-5));
  TEST_ASSERT_DOUBLE_WITHIN(1e-9, 0.0, (double)m.entradaEfectiva((lab::real)-0.05));
}

// Ventana de 1 s (1 Hz): la cuenta se divide entre 500 y la lectura queda
// en la misma escala que con la ventana de 10 ms, con pasos de 2 mV.
void test_ventana_1hz() {
  lab::Laboratorio L;
  lab::ConfigLab c;
  c.modo = lab::Modo::Abierto;
  c.medida = lab::Medida::Tesis;
  c.periodoResetUs = 1000000;
  c.ref = 1;
  L.configurar(c);
  L.iniciar();
  for (uint64_t k = 0; k < 250000; ++k) L.paso(0, 0);  // 7.5 s
  TEST_ASSERT_DOUBLE_WITHIN(0.01, 916.1 / 188.9, (double)L.y());
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_ganancia_continua);
  RUN_TEST(test_zona_muerta);
  RUN_TEST(test_tope_por_disturbio);
  RUN_TEST(test_lazo_cerrado_tesis);
  RUN_TEST(test_fase_no_minima);
  RUN_TEST(test_saturacion_entrada);
  RUN_TEST(test_ventana_1hz);
  return UNITY_END();
}
