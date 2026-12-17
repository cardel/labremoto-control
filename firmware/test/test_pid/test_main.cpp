#include <unity.h>
#include "pid.h"

void setUp() {}
void tearDown() {}

static lab::PidConfig cfg(double kp, double ki, double kd, double ts) {
  lab::PidConfig c;
  c.kp = (lab::real)kp; c.ki = (lab::real)ki; c.kd = (lab::real)kd; c.ts = (lab::real)ts;
  return c;
}

void test_proporcional() {
  lab::Pid p(cfg(2, 0, 0, 0.01));
  TEST_ASSERT_DOUBLE_WITHIN(1e-6, 1.0, (double)p.paso(1.0, 0.5));
}

// I[k] = I[k-1] + Ki*Ts*e: con e = 1 constante, I[n] = n*Ki*Ts.
void test_integral() {
  lab::Pid p(cfg(0, 0.25, 0, 0.01));
  lab::real u = 0;
  for (int i = 0; i < 100; ++i) u = p.paso(1, 0);
  TEST_ASSERT_DOUBLE_WITHIN(1e-5, 0.25, (double)u);
}

void test_derivativo() {
  lab::Pid p(cfg(0, 0, 0.1, 0.01));
  TEST_ASSERT_DOUBLE_WITHIN(1e-6, 0.0, (double)p.paso(0, 0));  // primer paso sin derivada
  TEST_ASSERT_DOUBLE_WITHIN(1e-4, 10.0, (double)p.paso(1, 0)); // 0.1*(1-0)/0.01
  TEST_ASSERT_DOUBLE_WITHIN(1e-6, 0.0, (double)p.paso(1, 0));
}

void test_saturacion_sin_y_con_antisaturacion() {
  lab::PidConfig c = cfg(0, 100, 0, 0.1);
  lab::Pid sin(c);
  c.antisaturacion = true;
  lab::Pid con(c);
  for (int i = 0; i < 50; ++i) { sin.paso(1, 0); con.paso(1, 0); }
  TEST_ASSERT_DOUBLE_WITHIN(1e-6, 10.0, (double)sin.salida());
  TEST_ASSERT_DOUBLE_WITHIN(1e-6, 10.0, (double)con.salida());
  TEST_ASSERT_TRUE(sin.integral() > 400);    // se acumula sin tope
  TEST_ASSERT_TRUE(con.integral() <= 10.0f); // se congela al saturar
  // Al invertir el error, el que tiene antisaturacion sale de la saturacion antes.
  sin.paso(-1, 0);
  con.paso(-1, 0);
  TEST_ASSERT_TRUE(con.salida() < sin.salida());
}

void test_compensacion_zona_muerta() {
  lab::PidConfig c = cfg(1, 0, 0, 0.01);
  c.zonaMuerta = (lab::real)0.1;
  lab::Pid p(c);
  TEST_ASSERT_DOUBLE_WITHIN(1e-6, 0.15, (double)p.paso(0.05, 0));
  TEST_ASSERT_DOUBLE_WITHIN(1e-6, -0.15, (double)p.paso(-0.05, 0));
  TEST_ASSERT_DOUBLE_WITHIN(1e-9, 0.0, (double)p.paso(0, 0));
}

void test_reinicio() {
  lab::Pid p(cfg(0, 1, 0, 0.1));
  p.paso(1, 0);
  p.reiniciar();
  TEST_ASSERT_DOUBLE_WITHIN(1e-9, 0.0, (double)p.integral());
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_proporcional);
  RUN_TEST(test_integral);
  RUN_TEST(test_derivativo);
  RUN_TEST(test_saturacion_sin_y_con_antisaturacion);
  RUN_TEST(test_compensacion_zona_muerta);
  RUN_TEST(test_reinicio);
  return UNITY_END();
}
