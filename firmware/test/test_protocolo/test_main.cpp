#include <string.h>
#include <unity.h>
#include "protocolo.h"

void setUp() {}
void tearDown() {}

static lab::ConfigLab sombra;
static char resp[256];

static lab::Comando orden(const char* s, bool esperado = true) {
  lab::Comando c;
  bool ok = lab::Protocolo::interpretar(s, c, sombra, resp, sizeof resp);
  TEST_ASSERT_EQUAL_MESSAGE(esperado, ok, resp);
  return c;
}

void test_ganancias() {
  lab::Comando c = orden("PID 0.03 0.25 0");
  TEST_ASSERT_EQUAL(lab::Comando::Ganancias, c.tipo);
  TEST_ASSERT_DOUBLE_WITHIN(1e-7, 0.25, (double)c.v[1]);
  TEST_ASSERT_EQUAL_STRING("OK PID", resp);
  c = orden("KD 0.5");
  TEST_ASSERT_EQUAL(lab::Comando::Kd, c.tipo);
  TEST_ASSERT_DOUBLE_WITHIN(1e-7, 0.5, (double)sombra.pid.kd);
}

void test_referencia_y_rangos() {
  TEST_ASSERT_EQUAL(lab::Comando::Ref, orden("REF -2.5").tipo);
  orden("REF 11", false);
  orden("REF uno", false);
  orden("DIST 11", false);
  orden("MUESTRA 0", false);
  TEST_ASSERT_EQUAL(lab::Comando::PeriodoMuestra, orden("MUESTRA 5").tipo);
  TEST_ASSERT_EQUAL_UINT32(5000, sombra.periodoMuestraUs);
}

void test_opciones() {
  lab::Comando c = orden("MODO POSICION");
  TEST_ASSERT_EQUAL(lab::Comando::FijarModo, c.tipo);
  TEST_ASSERT_EQUAL((int)lab::Modo::Posicion, c.i);
  TEST_ASSERT_EQUAL((int)lab::Medida::Cuadratura, orden("MEDIDA CUAD").i);
  TEST_ASSERT_EQUAL((int)lab::Planta::Real, orden("PLANTA REAL").i);
  orden("MODO RAPIDO", false);
  orden("FILTRO 2", false);
  TEST_ASSERT_EQUAL(1, orden("AW 1").i);
}

void test_motor_y_codificador() {
  lab::Comando c = orden("MODELO MOTOR");
  TEST_ASSERT_EQUAL(lab::Comando::FijarModeloSim, c.tipo);
  TEST_ASSERT_EQUAL((int)lab::ModeloSim::Motor, c.i);
  TEST_ASSERT_EQUAL((int)lab::ModeloSim::Identificado, orden("MODELO IDENT").i);
  orden("MODELO DC", false);
  c = orden("PPR 256");
  TEST_ASSERT_EQUAL(lab::Comando::Pulsos, c.tipo);
  TEST_ASSERT_EQUAL_DOUBLE(256.0, (double)c.v[0]);
  orden("PPR 0", false);
  orden("PPR 2.5", false);
  orden("PPR 5000", false);
  TEST_ASSERT_EQUAL(0, orden("RETMOTOR 0").i);
  orden("ESTADO?");
  TEST_ASSERT_NOT_NULL(strstr(resp, "sim=IDENT ppr=256"));
}

void test_estado_e_inicio() {
  orden("PLANTA SIM");
  orden("ESTADO?");
  TEST_ASSERT_NOT_NULL(strstr(resp, "planta=SIM"));
  TEST_ASSERT_EQUAL(lab::Comando::Inicio, orden("INICIO").tipo);
  TEST_ASSERT_EQUAL(lab::Comando::Paro, orden("PARO").tipo);
  TEST_ASSERT_EQUAL(lab::Comando::Tiempos, orden("TIEMPOS?").tipo);
  orden("BORRAR", false);
  TEST_ASSERT_EQUAL_STRING("ERR orden desconocida: BORRAR", resp);
}

void test_lineas_por_caracter() {
  lab::Protocolo p;
  const char* s = "REF 1\r\nKP 2\n";
  int lineas = 0;
  for (const char* c = s; *c; ++c)
    if (p.alimentar(*c)) {
      ++lineas;
      TEST_ASSERT_EQUAL_STRING(lineas == 1 ? "REF 1" : "KP 2", p.linea());
    }
  TEST_ASSERT_EQUAL(2, lineas);
  for (int i = 0; i < 200; ++i) p.alimentar('x');
  TEST_ASSERT_TRUE(p.alimentar('\n'));
  lab::Comando c;
  TEST_ASSERT_FALSE(lab::Protocolo::interpretar(p.linea(), c, sombra, resp, sizeof resp));
  TEST_ASSERT_EQUAL_STRING("ERR linea larga", resp);
}

void test_formato_muestra() {
  lab::Muestra m{1250000, 1, (lab::real)0.5, (lab::real)-0.25};
  char out[96];
  int n = lab::Protocolo::formatearMuestra(m, out, sizeof out);
  TEST_ASSERT_EQUAL_STRING("M 1250.00 1.00000 0.50000 -0.25000\n", out);
  TEST_ASSERT_EQUAL(35, n);
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_ganancias);
  RUN_TEST(test_referencia_y_rangos);
  RUN_TEST(test_opciones);
  RUN_TEST(test_motor_y_codificador);
  RUN_TEST(test_estado_e_inicio);
  RUN_TEST(test_lineas_por_caracter);
  RUN_TEST(test_formato_muestra);
  return UNITY_END();
}
