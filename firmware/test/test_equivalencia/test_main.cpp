// Equivalencia entre el metodo de la tesis (bloques C toto y coto del
// anexo B, compilados sin cambios de logica) y lab::DecodificadorTesis.
// Las dos cadenas reciben las mismas secuencias y se comparan en cada paso
// por igualdad de bits.
#include <string.h>
#include <stdint.h>
#include <random>
#include <unity.h>
#include <scicos/scicos_block4.h>

#include "decodificador_tesis.h"
#include "planta.h"

extern "C" void toto(scicos_block* block, int flag);
extern "C" void coto(scicos_block* block, int flag);

void setUp() {}
void tearDown() {}

namespace {

bool mismosBits(double x, double y) { return memcmp(&x, &y, sizeof x) == 0; }

// Topologia de la figura 49 con los bloques originales: registro de
// desplazamiento de dos posiciones sobre A y sobre el reset, toto con sus
// salidas realimentadas por un retardo, FFD (D = A, reloj = B), filtro de
// sentido opcional (paso 6) y coto con su salida anterior realimentada.
struct CadenaLegada {
  double u1[6] = {0}, y1[2] = {0}, u2[4] = {0}, y2[1] = {0};
  void* in1[1] = {u1};
  void* out1[1] = {y1};
  void* in2[1] = {u2};
  void* out2[1] = {y2};
  scicos_block b1{1, 1, in1, out1};
  scicos_block b2{1, 1, in2, out2};
  double aPrev = 0, rPrev = 0, q = 0, bPrev = 0, s = 0, qPrev = 0, sPrev = 0;
  bool filtro = false;

  void paso(int a, int b, int r) {
    u1[0] = a; u1[1] = aPrev; u1[2] = r; u1[3] = rPrev; u1[4] = y1[0]; u1[5] = y1[1];
    toto(&b1, 1);
    aPrev = a; rPrev = r;
    if (b == 1 && bPrev == 0) q = a;
    bPrev = b;
    double sent = q;
    if (filtro) { if (q == qPrev) s = q; qPrev = q; sent = s; }
    u2[0] = sent; u2[1] = y1[1]; u2[2] = y2[0]; u2[3] = sPrev;
    coto(&b2, 1);
    sPrev = sent;
  }
};

void comparar(const CadenaLegada& L, const lab::DecodificadorTesis& N, long paso) {
  if (L.y1[0] != N.contador().cuenta() || L.y1[1] != N.contador().ultimo() ||
      !mismosBits(L.y2[0], N.velocidadDouble())) {
    char msg[200];
    snprintf(msg, sizeof msg, "paso %ld: toto y0=%g y1=%g coto=%g | nuevo %d %d %g", paso,
             L.y1[0], L.y1[1], L.y2[0], (int)N.contador().cuenta(), (int)N.contador().ultimo(),
             N.velocidadDouble());
    TEST_FAIL_MESSAGE(msg);
  }
}

}  // namespace

// Todas las secuencias de (A, reset) de longitud 10 sobre toto: 4^10.
void test_toto_exhaustivo_longitud_10() {
  long casos = 0;
  for (uint32_t s = 0; s < (1u << 20); ++s) {
    double u[6] = {0}, y[2] = {0};
    void* in[1] = {u};
    void* out[1] = {y};
    scicos_block blk{1, 1, in, out};
    lab::ContadorFlancos c;
    double aPrev = 0, rPrev = 0;
    for (int k = 0; k < 10; ++k) {
      int a = (s >> (2 * k)) & 1, r = (s >> (2 * k + 1)) & 1;
      u[0] = a; u[1] = aPrev; u[2] = r; u[3] = rPrev; u[4] = y[0]; u[5] = y[1];
      toto(&blk, 1);
      c.paso(a, r);
      aPrev = a; rPrev = r;
      ++casos;
      if (y[0] != c.cuenta() || y[1] != c.ultimo()) TEST_FAIL_MESSAGE("toto difiere");
    }
  }
  TEST_ASSERT_EQUAL(10L << 20, casos);
}

// coto paso a paso con sentido 0, 1 y ambiguo (0.5 en el original, 2 en el
// nuevo), cuentas de 0 a 60 y su propia salida realimentada.
void test_coto_aleatorio() {
  std::mt19937 g(2010);
  double u[4] = {0}, y[1] = {0};
  void* in[1] = {u};
  void* out[1] = {y};
  scicos_block blk{1, 1, in, out};
  lab::AjusteVelocidad aj;
  double sPrev = 0;
  for (long k = 0; k < 1000000; ++k) {
    int s = static_cast<int>(g() % 3);
    int32_t n = static_cast<int32_t>(g() % 61);
    u[0] = s == 2 ? 0.5 : s; u[1] = n; u[2] = y[0]; u[3] = sPrev;
    coto(&blk, 1);
    sPrev = u[0];
    aj.paso(s, n);
    if (!mismosBits(y[0], aj.voltiosDouble())) TEST_FAIL_MESSAGE("coto difiere");
  }
}

static void cadenaAleatoria(bool filtro, uint32_t semilla) {
  std::mt19937 g(semilla);
  CadenaLegada L;
  L.filtro = filtro;
  lab::DecodificadorTesis N;
  N.usarFiltro(filtro);
  for (long k = 0; k < 2000000; ++k) {
    int a = g() & 1, b = g() & 1, r = (g() % 50) < 25 ? (int)((k / 333) & 1) : (int)(g() & 1);
    L.paso(a, b, r);
    N.paso(a, b, r);
    comparar(L, N, k);
  }
}
void test_cadena_aleatoria_sin_filtro() { cadenaAleatoria(false, 1); }
void test_cadena_aleatoria_con_filtro() { cadenaAleatoria(true, 2); }

// Senales de un codificador a velocidades de la tabla 4 (250 Hz a 4591 Hz,
// 0.5 V a 9.18 V en la escala de 500 Hz/V), en los dos sentidos, con
// cambios de sentido, muestreadas cada 30 us con reset de 100 Hz.
static void cadenaCodificador(bool filtro) {
  const double ts = 30e-6;
  const double vel[] = {0.5, 1.0, 2.0, 4.68, 6.0, 9.1828, -0.4752, -5.0606, -9.1828, 3.3};
  CadenaLegada L;
  L.filtro = filtro;
  lab::DecodificadorTesis N;
  N.usarFiltro(filtro);
  lab::CodificadorVirtual cv;
  lab::RelojReset reloj(30, 10000);
  uint64_t k = 0;
  for (double v : vel) {
    for (int i = 0; i < 20000; ++i, ++k) {  // 0.6 s por velocidad
      int a = cv.a(), b = cv.b(), r = reloj.valor(k);
      L.paso(a, b, r);
      N.paso(a, b, r);
      comparar(L, N, (long)k);
      cv.paso(v, ts);
    }
    // Al final de cada tramo la medida queda a una cuenta (0.2 V) de v.
    TEST_ASSERT_DOUBLE_WITHIN(0.2 + 1e-9, v, N.velocidadDouble());
  }
}
void test_cadena_codificador_sin_filtro() { cadenaCodificador(false); }
void test_cadena_codificador_con_filtro() { cadenaCodificador(true); }

// Cuentas de la seccion 4.3.2.4.1: a 250 Hz la ventana de 10 ms cuenta 2 o
// 3 flancos; a 4591 Hz, 45 o 46 (la tesis redondea el maximo a 50).
void test_cuentas_extremos_tesis() {
  const double fs[] = {250.0, 4591.4};
  const int lo[] = {2, 45}, hi[] = {3, 46};
  for (int j = 0; j < 2; ++j) {
    lab::CodificadorVirtual cv;
    lab::RelojReset reloj(30, 10000);
    lab::DecodificadorTesis N;
    int mn = 1000, mx = -1;
    for (uint64_t k = 0; k < 100000; ++k) {
      N.paso(cv.a(), cv.b(), reloj.valor(k));
      cv.paso(fs[j] / 500.0, 30e-6);
      if (k > 1000) {
        int c = N.contador().ultimo();
        if (c < mn) mn = c;
        if (c > mx) mx = c;
      }
    }
    TEST_ASSERT_TRUE(mn >= lo[j] && mx <= hi[j]);
  }
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_toto_exhaustivo_longitud_10);
  RUN_TEST(test_coto_aleatorio);
  RUN_TEST(test_cadena_aleatoria_sin_filtro);
  RUN_TEST(test_cadena_aleatoria_con_filtro);
  RUN_TEST(test_cadena_codificador_sin_filtro);
  RUN_TEST(test_cadena_codificador_con_filtro);
  RUN_TEST(test_cuentas_extremos_tesis);
  return UNITY_END();
}
