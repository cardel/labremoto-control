#include "api_lab.h"

#include <vector>

#include "laboratorio.h"

namespace {

lab::ConfigLab g_config;
std::vector<double> g_t, g_r, g_y, g_u, g_v, g_i;
unsigned g_errores = 0;

}  // namespace

extern "C" {

void lab_reiniciar(void) {
  g_config = lab::ConfigLab();
  g_config.planta = lab::Planta::Simulada;
}

void lab_fijar_ganancias(double kp, double ki, double kd) {
  g_config.pid.kp = static_cast<lab::real>(kp);
  g_config.pid.ki = static_cast<lab::real>(ki);
  g_config.pid.kd = static_cast<lab::real>(kd);
}

void lab_fijar_referencia(double ref) { g_config.ref = static_cast<lab::real>(ref); }

void lab_fijar_modo(int modo) {
  g_config.modo = modo == 0 ? lab::Modo::Abierto : modo == 2 ? lab::Modo::Posicion : lab::Modo::Velocidad;
}

void lab_fijar_medida(int medida) {
  g_config.medida = medida == 1 ? lab::Medida::Cuadratura
                    : medida == 2 ? lab::Medida::Ideal
                                  : lab::Medida::Tesis;
}

void lab_fijar_ventana_us(unsigned us) { g_config.periodoResetUs = us >= 2000 ? us : 2000; }

void lab_fijar_modelo(int modelo) {
  g_config.modeloSim = modelo == 1 ? lab::ModeloSim::Motor : lab::ModeloSim::Identificado;
}

void lab_fijar_pulsos(unsigned pulsos) { g_config.pulsosVuelta = pulsos >= 1 ? pulsos : 1024; }

void lab_fijar_retardo_motor(int activo) { g_config.retardoMotor = activo != 0; }

void lab_fijar_antisaturacion(int activa) { g_config.pid.antisaturacion = activa != 0; }

void lab_fijar_filtro_sentido(int activo) { g_config.filtroSentido = activo != 0; }

int lab_simular(double duracion, int cada, double t_dist, double x_dist) {
  if (cada < 1) cada = 1;
  lab::Laboratorio L;
  lab::ConfigLab c = g_config;
  c.disturbio = 0;
  L.configurar(c);
  L.iniciar();
  const double ts = c.tsUs * 1e-6;
  const long n = static_cast<long>(duracion / ts + 0.5) + 1;
  const long kDist = x_dist > 0 ? static_cast<long>(t_dist / ts + 0.5) : n;
  g_t.clear(); g_r.clear(); g_y.clear(); g_u.clear(); g_v.clear(); g_i.clear();
  const size_t m = static_cast<size_t>(n / cada + 1);
  g_t.reserve(m); g_r.reserve(m); g_y.reserve(m); g_u.reserve(m); g_v.reserve(m); g_i.reserve(m);
  lab::Comando dist;
  dist.tipo = lab::Comando::Disturbio;
  dist.v[0] = static_cast<lab::real>(x_dist);
  for (long k = 0; k < n; ++k) {
    if (k == kDist) L.aplicar(dist);
    // La referencia y la velocidad del modelo se leen antes del paso, que
    // es cuando las usa el PID.
    const double v = static_cast<double>(L.velocidadModelo());
    const double i = static_cast<double>(L.corrienteModelo());
    const double u = static_cast<double>(L.paso(0, 0));
    if (k % cada == 0) {
      g_t.push_back(k * ts);
      g_r.push_back(static_cast<double>(c.ref));
      g_y.push_back(static_cast<double>(L.y()));
      g_u.push_back(u);
      g_v.push_back(v);
      g_i.push_back(i);
    }
  }
  g_errores = L.erroresCuadratura();
  return static_cast<int>(g_t.size());
}

const double* lab_t(void) { return g_t.data(); }
const double* lab_r(void) { return g_r.data(); }
const double* lab_y(void) { return g_y.data(); }
const double* lab_u(void) { return g_u.data(); }
const double* lab_v(void) { return g_v.data(); }
const double* lab_i(void) { return g_i.data(); }
unsigned lab_errores_cuadratura(void) { return g_errores; }

}  // extern "C"
