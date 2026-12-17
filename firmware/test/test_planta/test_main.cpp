#include <unity.h>
#include "laboratorio.h"
#include "planta.h"
#include "planta_motor.h"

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

// --- motor fisico con freno (src/labremoto/motor.py) ----------------------

// Ganancia en continua del motor ajustado: -C A^-1 B = 4.8444 V/V
// (motor.ganancia_dc en Python), 0.1 % por debajo de la de la ec. (7).
void test_motor_ganancia_continua() {
  lab::ModeloMotor m;
  for (int i = 0; i < 500000; ++i) m.paso(1);  // 15 s
  TEST_ASSERT_DOUBLE_WITHIN(2e-3, 4.84437, (double)m.salida());
  TEST_ASSERT_DOUBLE_WITHIN(1e-3, 0.0, (double)m.corriente());  // sin rozamiento ni freno
}

// La entrada tarda kRetardo periodos (86 ms) en llegar al motor.
void test_motor_retardo() {
  lab::ModeloMotor m;
  for (unsigned i = 0; i < lab::ModeloMotor::kRetardo; ++i) m.paso(1);
  TEST_ASSERT_EQUAL_DOUBLE(0.0, (double)m.corriente());
  m.paso(1);
  TEST_ASSERT_TRUE(m.corriente() > 0);
  lab::ModeloMotor sin;
  sin.fijarRetardo(false);
  sin.paso(1);
  sin.paso(1);
  TEST_ASSERT_TRUE(sin.corriente() > 0);
}

// Con el freno en 2 y la entrada saturada, la corriente llega a 2 A y la
// velocidad se queda en la de la ec. (8): 7.09 * 2^-1.13 = 3.2395 V.
void test_motor_freno_ec8() {
  lab::ModeloMotor m;
  m.fijarDisturbio(2);
  for (int i = 0; i < 1000000; ++i) m.paso(5);  // 30 s
  TEST_ASSERT_DOUBLE_WITHIN(5e-3, 3.23953, (double)m.salida());
  TEST_ASSERT_DOUBLE_WITHIN(1e-3, 2.0, (double)m.corriente());
  TEST_ASSERT_EQUAL_DOUBLE(0.0, lab::ModeloMotor::coeficienteFreno(0));
}

// En velocidad constante el canal A da 500 Hz por voltio con 1024 pulsos y
// B va atrasada: la cuadratura cuenta hacia adelante y sin errores.
void test_motor_codificador() {
  lab::ModeloMotor m;
  lab::DecodificadorCuadratura q;
  for (int i = 0; i < 500000; ++i) m.paso(1);
  q.reiniciar(m.a(), m.b());
  int subidas = 0, aPrev = m.a();
  const int n = 33333;  // 1 s
  double v = 0;
  for (int i = 0; i < n; ++i) {
    m.paso(1);
    v += (double)m.salida() / n;
    q.flanco(m.a(), m.b());
    if (m.a() && !aPrev) ++subidas;
    aPrev = m.a();
  }
  TEST_ASSERT_INT_WITHIN(2, (int)(500 * v * n * 30e-6), subidas);
  TEST_ASSERT_INT_WITHIN(8, 4 * subidas, q.posicion());
  TEST_ASSERT_EQUAL_UINT32(0, q.errores());
}

// PI de la tesis sobre el motor con cada medida y dos codificadores: la
// lectura conserva la escala de 500 Hz/V con 1024 pulsos y llega a 1 V.
void test_motor_lazo_cerrado() {
  const lab::Medida medidas[] = {lab::Medida::Ideal, lab::Medida::Tesis, lab::Medida::Cuadratura};
  const uint32_t pulsos[] = {1024, 256};
  for (uint32_t p : pulsos)
    for (lab::Medida md : medidas) {
      lab::Laboratorio L;
      lab::ConfigLab c;
      c.medida = md;
      c.ref = 1;
      c.modeloSim = lab::ModeloSim::Motor;
      c.pulsosVuelta = p;
      L.configurar(c);
      L.iniciar();
      lab::real suma = 0;
      int n = 0;
      for (uint64_t k = 0; k < 500000; ++k) {
        L.paso(0, 0);
        if (k > 400000) { suma += L.y(); ++n; }
      }
      const double tol = md == lab::Medida::Ideal ? 0.01 : (p == 1024 ? 0.2 : 0.8);
      TEST_ASSERT_DOUBLE_WITHIN(tol, 1.0, (double)(suma / n));
      TEST_ASSERT_DOUBLE_WITHIN(0.02, 1.0, (double)L.velocidadModelo());
      TEST_ASSERT_EQUAL_UINT32(0, L.erroresCuadratura());
    }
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
  RUN_TEST(test_motor_ganancia_continua);
  RUN_TEST(test_motor_retardo);
  RUN_TEST(test_motor_freno_ec8);
  RUN_TEST(test_motor_codificador);
  RUN_TEST(test_motor_lazo_cerrado);
  return UNITY_END();
}
