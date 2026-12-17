#include <unity.h>
#include "decodificador_cuadratura.h"
#include "decodificador_tesis.h"
#include "planta.h"

void setUp() {}
void tearDown() {}

// Un ciclo completo en sentido positivo (A adelanta a B) suma 4.
void test_ciclo_positivo_y_negativo() {
  lab::DecodificadorCuadratura d;
  d.reiniciar(0, 0);
  const int a[] = {1, 1, 0, 0}, b[] = {0, 1, 1, 0};
  for (int i = 0; i < 4; ++i) d.flanco(a[i], b[i]);
  TEST_ASSERT_EQUAL_INT32(4, d.posicion());
  for (int i = 2; i >= 0; --i) d.flanco(a[i], b[i]);
  d.flanco(0, 0);
  TEST_ASSERT_EQUAL_INT32(0, d.posicion());
  TEST_ASSERT_EQUAL_UINT32(0, d.errores());
}

// Saltar un estado (cambian A y B a la vez) es un pulso perdido.
void test_transicion_invalida() {
  lab::DecodificadorCuadratura d;
  d.reiniciar(0, 0);
  d.flanco(1, 1);
  d.flanco(0, 0);
  TEST_ASSERT_EQUAL_UINT32(2, d.errores());
  TEST_ASSERT_EQUAL_INT32(0, d.posicion());
}

// Mismo signo que el FFD de la tesis y misma escala por ventana.
void test_signo_y_escala_coinciden_con_la_tesis() {
  const double vel[] = {3.0, -3.0, 9.0, -0.6};
  for (double v : vel) {
    lab::CodificadorVirtual cv;
    lab::RelojReset reloj(30, 10000);
    lab::DecodificadorTesis t;
    lab::DecodificadorCuadratura q;
    q.reiniciar(cv.a(), cv.b());
    int rPrev = 0;
    for (uint64_t k = 0; k < 40000; ++k) {
      int r = reloj.valor(k);
      t.paso(cv.a(), cv.b(), r);
      q.flanco(cv.a(), cv.b());
      if (r == 1 && rPrev == 0) q.cerrarVentana();
      rPrev = r;
      cv.paso(v, 30e-6);
    }
    TEST_ASSERT_EQUAL_UINT32(0, q.errores());
    TEST_ASSERT_DOUBLE_WITHIN(0.2 + 1e-6, v, (double)q.velocidad());
    TEST_ASSERT_DOUBLE_WITHIN(0.2 + 1e-6, v, (double)t.velocidad());
  }
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_ciclo_positivo_y_negativo);
  RUN_TEST(test_transicion_invalida);
  RUN_TEST(test_signo_y_escala_coinciden_con_la_tesis);
  return UNITY_END();
}
