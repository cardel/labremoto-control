#include "laboratorio.h"

namespace lab {

void Laboratorio::configurar(const ConfigLab& c) {
  c_ = c;
  ts_ = static_cast<real>(c_.tsUs) * static_cast<real>(1e-6);
  c_.pid.ts = ts_;
  pid_.configurar(c_.pid);
  ModeloServoConfig mc;
  mc.disturbio = c_.disturbio;
  modelo_.configurar(mc);
  // El modelo discreto solo vale con su periodo; con otro la planta
  // simulada no se ofrece (el Arduino Uno corre a 1 ms con planta externa).
  if (c_.tsUs != ModeloServo::kTsUs) c_.planta = Planta::Real;
  reloj_.configurar(c_.tsUs, c_.periodoResetUs);
  // 500 Hz por voltio: la cuenta de una ventana de T s se divide entre 500 T.
  const int32_t divisor = static_cast<int32_t>(c_.periodoResetUs / 2000);
  tesis_.fijarDivisor(divisor);
  cuad_.fijarDivisor(divisor);
  retardoUs_ = c_.retardo > 0 ? static_cast<uint64_t>(c_.retardo * static_cast<real>(1e6)) : 0;
  tesis_.usarFiltro(c_.filtroSentido);
}

void Laboratorio::aplicar(const Comando& cmd) {
  ConfigLab c = c_;
  switch (cmd.tipo) {
    case Comando::Ganancias: c.pid.kp = cmd.v[0]; c.pid.ki = cmd.v[1]; c.pid.kd = cmd.v[2]; break;
    case Comando::Kp: c.pid.kp = cmd.v[0]; break;
    case Comando::Ki: c.pid.ki = cmd.v[0]; break;
    case Comando::Kd: c.pid.kd = cmd.v[0]; break;
    case Comando::Ref: c.ref = cmd.v[0]; break;
    case Comando::Retardo: c.retardo = cmd.v[0]; break;
    case Comando::FijarModo: c.modo = static_cast<Modo>(cmd.i); break;
    case Comando::FijarPlanta:
      c.planta = static_cast<Planta>(cmd.i);
      if (c.tsUs != ModeloServo::kTsUs) c.planta = Planta::Real;
      break;
    case Comando::FijarMedida: c.medida = static_cast<Medida>(cmd.i); break;
    case Comando::Filtro: c.filtroSentido = cmd.i != 0; break;
    case Comando::Antisaturacion: c.pid.antisaturacion = cmd.i != 0; break;
    case Comando::ZonaMuerta: c.pid.zonaMuerta = cmd.v[0]; break;
    case Comando::Disturbio: c.disturbio = cmd.v[0]; break;
    case Comando::PeriodoMuestra: c.periodoMuestraUs = static_cast<uint32_t>(cmd.v[0] * 1000); break;
    case Comando::Inicio: iniciar(); return;
    case Comando::Paro: parar(); return;
    default: return;
  }
  // Las ganancias y la referencia cambian sin reiniciar el estado del lazo.
  c_ = c;
  c_.pid.ts = ts_;
  PidConfig pc = c_.pid;
  pid_.configurar(pc);
  modelo_.fijarDisturbio(c_.disturbio);
  tesis_.usarFiltro(c_.filtroSentido);
  retardoUs_ = c_.retardo > 0 ? static_cast<uint64_t>(c_.retardo * static_cast<real>(1e6)) : 0;
}

void Laboratorio::iniciar() {
  configurar(c_);
  pid_.reiniciar();
  modelo_.reiniciar();
  codVirtual_.reiniciar();
  tesis_.reiniciar();
  cuad_.reiniciar(codVirtual_.a(), codVirtual_.b());
  rPrev_ = 0;
  k_ = 0;
  proximaMuestraUs_ = 0;
  pos_ = 0; y_ = 0; u_ = 0;
  hayMuestra_ = false;
  corriendo_ = true;
}

real Laboratorio::paso(int aHw, int bHw) {
  hayMuestra_ = false;
  if (!corriendo_) return 0;
  const bool sim = c_.planta == Planta::Simulada;
  int a = sim ? codVirtual_.a() : aHw;
  int b = sim ? codVirtual_.b() : bHw;
  int r = reloj_.valor(k_);
  bool flancoReset = (r == 1 && rPrev_ == 0);
  rPrev_ = r;

  real yVel = 0;
  switch (c_.medida) {
    case Medida::Tesis:
      tesis_.paso(a, b, r);
      yVel = tesis_.velocidad();
      break;
    case Medida::Cuadratura:
      // Con la planta simulada se muestrea aqui; con la real llama la ISR.
      if (sim) cuad_.flanco(a, b);
      if (flancoReset) cuad_.cerrarVentana();
      yVel = cuad_.velocidad();
      break;
    case Medida::Ideal:
      yVel = sim ? modelo_.salida() : 0;
      break;
  }
  pos_ += yVel * ts_;  // integrador por software (tesis, 4.3.2.4.4)
  y_ = (c_.modo == Modo::Posicion) ? pos_ : yVel;

  const uint64_t tUs = k_ * c_.tsUs;
  real ref = (tUs >= retardoUs_) ? c_.ref : 0;
  if (c_.modo == Modo::Abierto) {
    u_ = ref;
    if (u_ > c_.pid.umax) u_ = c_.pid.umax;
    if (u_ < c_.pid.umin) u_ = c_.pid.umin;
  } else {
    u_ = pid_.paso(ref, y_);
  }

  if (sim) {
    modelo_.paso(u_);
    codVirtual_.paso(modelo_.salida(), ts_);
  }

  if (tUs >= proximaMuestraUs_) {
    m_ = Muestra{tUs, ref, y_, u_};
    hayMuestra_ = true;
    proximaMuestraUs_ += c_.periodoMuestraUs;
  }
  ++k_;
  return u_;
}

}  // namespace lab
