#include <unity.h>
#include "laboratorio.h"
#include "planta.h"

void setUp() {}
void tearDown() {}

// Ganancia en continua b0/a0 = 916.1/188.9.
void test_ganancia_continua() {
  lab::ModeloServo m;
  for (int i = 0; i < 300000; ++i) m.paso(1, (lab::real)30e-6);  // 9 s
  TEST_ASSERT_DOUBLE_WITHIN(2e-3, 916.1 / 188.9, (double)m.salida());
}

void test_zona_muerta() {
  lab::ModeloServo m;
  for (int i = 0; i < 100000; ++i) m.paso((lab::real)0.09, (lab::real)30e-6);
  TEST_ASSERT_DOUBLE_WITHIN(1e-9, 0.0, (double)m.salida());
}

// Ecuacion 8: con disturbio 2 el tope es 7.09*2^-1.13 = 3.23 V.
void test_tope_por_disturbio() {
  lab::ModeloServoConfig c;
  c.disturbio = 2;
  lab::ModeloServo m(c);
  for (int i = 0; i < 300000; ++i) m.paso(2, (lab::real)30e-6);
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

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_ganancia_continua);
  RUN_TEST(test_zona_muerta);
  RUN_TEST(test_tope_por_disturbio);
  RUN_TEST(test_lazo_cerrado_tesis);
  return UNITY_END();
}
