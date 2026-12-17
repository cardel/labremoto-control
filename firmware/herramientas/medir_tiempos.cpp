// Mide en el PC cuanto tarda cada parte del lazo, como cota relativa para
// los tiempos de ejecucion del modelo de UPPAAL. No reemplaza la medida en
// el ESP32 (orden TIEMPOS? del firmware).
//   g++ -O2 -std=gnu++17 [-DLAB_REAL_FLOAT] -I lib/labcore/src \
//       herramientas/medir_tiempos.cpp lib/labcore/src/*.cpp -o /tmp/medir
#include <stdio.h>
#include <time.h>
#include <algorithm>
#include <vector>

#include "laboratorio.h"
#include "protocolo.h"

static double ahoraNs() {
  timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec * 1e9 + t.tv_nsec;
}

// Mide lotes de 1000 llamadas y reporta la mediana y el maximo por llamada.
template <typename F>
static void medir(const char* nombre, F f) {
  std::vector<double> v;
  for (int lote = 0; lote < 2000; ++lote) {
    double a = ahoraNs();
    for (int i = 0; i < 1000; ++i) f(i);
    v.push_back((ahoraNs() - a) / 1000.0);
  }
  std::sort(v.begin(), v.end());
  printf("%-34s mediana %8.2f ns   p99 %8.2f ns\n", nombre, v[v.size() / 2], v[v.size() * 99 / 100]);
}

volatile int sumidero;

int main() {
  printf("real = %s\n", sizeof(lab::real) == 4 ? "float" : "double");
  lab::DecodificadorTesis dt;
  medir("DecodificadorTesis::paso", [&](int i) { dt.paso(i & 1, (i >> 1) & 1, (i >> 9) & 1); sumidero = dt.contador().cuenta() + dt.sentido(); });
  lab::DecodificadorCuadratura dq;
  const int sa[] = {0, 1, 1, 0}, sb[] = {0, 0, 1, 1};
  medir("DecodificadorCuadratura::flanco", [&](int i) { dq.flanco(sa[i & 3], sb[i & 3]); sumidero = dq.posicion(); });
  lab::Pid pid;
  medir("Pid::paso", [&](int i) { sumidero = (int)pid.paso(1, (lab::real)(i & 7) * (lab::real)0.1); });
  lab::ModeloServo m;
  medir("ModeloServo::paso (ZOH)", [&](int i) { m.paso((lab::real)((i & 1) + 0.5)); sumidero = (int)(m.salida() * 1000); });
  lab::ModeloMotor mm;
  mm.fijarDisturbio(3);
  medir("ModeloMotor::paso con retardo", [&](int i) { mm.paso((lab::real)((i & 1) + 0.5)); sumidero = (int)(mm.salida() * 1000); });
  mm.fijarRetardo(false);
  mm.fijarDisturbio(3);
  medir("ModeloMotor::paso sin retardo", [&](int i) { mm.paso((lab::real)((i & 1) + 0.5)); sumidero = (int)(mm.salida() * 1000); });
  const lab::Medida md[] = {lab::Medida::Tesis, lab::Medida::Cuadratura, lab::Medida::Ideal};
  const char* nom[] = {"Laboratorio::paso SIM+TESIS", "Laboratorio::paso SIM+CUAD", "Laboratorio::paso SIM+IDEAL"};
  const char* nomMotor[] = {"Laboratorio::paso MOTOR+TESIS", "Laboratorio::paso MOTOR+CUAD",
                            "Laboratorio::paso MOTOR+IDEAL"};
  for (int conMotor = 0; conMotor < 2; ++conMotor) {
    for (int j = 0; j < 3; ++j) {
      lab::Laboratorio L;
      lab::ConfigLab c;
      c.medida = md[j];
      c.ref = 1;
      if (conMotor) {
        c.modeloSim = lab::ModeloSim::Motor;
        c.disturbio = 3;
      }
      L.configurar(c);
      L.iniciar();
      medir(conMotor ? nomMotor[j] : nom[j], [&](int) { sumidero = (int)L.paso(0, 0); });
    }
  }
  {
    lab::Laboratorio L;
    lab::ConfigLab c;
    c.planta = lab::Planta::Real;
    c.ref = 1;
    L.configurar(c);
    L.iniciar();
    medir("Laboratorio::paso REAL+TESIS", [&](int i) { sumidero = (int)L.paso(i & 1, (i >> 1) & 1); });
  }
  char buf[96];
  lab::Muestra mu{1234567, 1, (lab::real)0.98765, (lab::real)0.4321};
  medir("Protocolo::formatearMuestra", [&](int) { sumidero = lab::Protocolo::formatearMuestra(mu, buf, sizeof buf); });
  return 0;
}
