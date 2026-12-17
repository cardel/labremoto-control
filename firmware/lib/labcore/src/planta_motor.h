// Motor DC con freno de corrientes parasitas, carga resonante y codificador
// incremental, para el modo de prueba y la simulacion en el PC. Es el mismo
// modelo que src/labremoto/motor.py (PlantaMotor) y que web/sim.js
// (crearMotor); los coeficientes vienen de modelo_motor_generado.h, que se
// genera desde web/modelos.json.
//
// Cada periodo de 30 us:
//  1. la entrada pasa por la zona muerta (0.1 V, p. 35) y la saturacion
//     (1.8 V y -1.9 V, tabla 4) y entra en una cola de kRetardoMuestras;
//  2. la tension de armadura Ka u se recorta a Ke wm +- R imax: el limite de
//     corriente de 2 A del modulo de potencia (tabla 15, p. 39); el paso no
//     tiene operaciones en double;
//  3. el estado avanza con esa entrada y el par del freno -cf wm, donde cf
//     sale de la ec. (8) (p. 40);
//  4. el angulo del eje de salida avanza ts wl y da los canales A y B con
//     los pulsos por vuelta configurados (1024 en el CB-1024L).
//
// La salida es la velocidad del eje de salida en la escala de la tesis
// (500 Hz del canal A por voltio con 1024 pulsos por vuelta).
#pragma once
#include <math.h>
#include <stdint.h>
#include "real.h"
#include "modelo_servo_generado.h"
#include "modelo_motor_generado.h"

namespace lab {

class ModeloMotor {
 public:
  static const unsigned kTsUs = motor_gen::kTsUs;
  static const unsigned kRetardo = motor_gen::kRetardoMuestras;

  ModeloMotor() {
    for (int i = 0; i < 4; ++i) {
      for (int j = 0; j < 4; ++j) ami_[i][j] = static_cast<real>(motor_gen::kAmI[i][j]);
      bu_[i] = static_cast<real>(motor_gen::kBu[i]);
      bf_[i] = static_cast<real>(motor_gen::kBf[i]);
      c_[i] = static_cast<real>(motor_gen::kC[i]);
    }
    // Constantes del limite de corriente, una sola vez: en el ESP32 la FPU es
    // de float y cada operacion en double del paso iria por software.
    uPorWm_ = static_cast<real>(motor_gen::kKe / motor_gen::kKa);
    uImax_ = static_cast<real>(motor_gen::kR * motor_gen::kImax / motor_gen::kKa);
    reiniciar();
  }

  // Con el retardo apagado el motor responde sin los 86 ms que pide el
  // ajuste a la ec. (7).
  void fijarRetardo(bool activo) { nd_ = activo ? kRetardo : 0; reiniciar(); }
  bool retardo() const { return nd_ != 0; }
  void fijarPulsos(uint32_t n) { pulsos_ = n > 0 ? n : motor_gen::kPulsosReferencia; }
  uint32_t pulsos() const { return pulsos_; }

  // Coeficiente viscoso del freno [N m s/rad] para el valor x de 0 a 10, como
  // motor.coeficiente_freno: la velocidad maxima es la de la ec. (8), con el
  // tope del limite de corriente o el de la tension con la entrada saturada.
  static double coeficienteFreno(double x) {
    if (x <= 0) return 0;
    using namespace motor_gen;
    const double v = servo_gen::kDistCoef * pow(x, servo_gen::kDistExp);
    const double wm = kN * v / kC[3];
    const double b = kBm + kBl / (kN * kN);
    const double cI = kKt * kImax / wm - b;
    const double cV = (kKa * servo_gen::kSatMax * kKt / wm - kKt * kKe) / kR - b;
    const double c = cI < cV ? cI : cV;
    return c > 0 ? c : 0;
  }
  void fijarDisturbio(real x) { cf_ = static_cast<real>(coeficienteFreno(static_cast<double>(x))); }
  real coefFreno() const { return cf_; }

  void reiniciar() {
    for (int i = 0; i < 4; ++i) x_[i] = comp_[i] = 0;
    for (unsigned i = 0; i < kRetardo; ++i) cola_[i] = 0;
    k_ = 0;
    ang_ = 0;
  }

  static real entradaEfectiva(real u) {
    const real zm = static_cast<real>(servo_gen::kZonaMuerta);
    if (u > -zm && u < zm) return 0;
    if (u > static_cast<real>(servo_gen::kSatMax)) u = static_cast<real>(servo_gen::kSatMax);
    if (u < static_cast<real>(servo_gen::kSatMin)) u = static_cast<real>(servo_gen::kSatMin);
    return u;
  }

  // Avanza un periodo con la entrada u retenida.
  void paso(real u) {
    using namespace motor_gen;
    real ud = entradaEfectiva(u);
    if (nd_) {
      const real sale = cola_[k_];
      cola_[k_] = ud;
      if (++k_ == nd_) k_ = 0;
      ud = sale;
    }
    const real wm = x_[1];
    const real umax = uPorWm_ * wm + uImax_;
    const real umin = uPorWm_ * wm - uImax_;
    if (ud > umax) ud = umax;
    if (ud < umin) ud = umin;
    const real tf = -cf_ * wm;
    real dx[4];
    for (int i = 0; i < 4; ++i) {
      real acc = bu_[i] * ud + bf_[i] * tf;
      for (int j = 0; j < 4; ++j) acc += ami_[i][j] * x_[j];
      dx[i] = acc;
    }
    ang_ += static_cast<real>(kTs) * x_[3];
    if (ang_ >= kDosPi) ang_ -= kDosPi;
    else if (ang_ < 0) ang_ += kDosPi;
#ifdef LAB_REAL_FLOAT
    for (int i = 0; i < 4; ++i) {  // suma compensada, como ModeloServo
      real y = dx[i] - comp_[i];
      real t = x_[i] + y;
      comp_[i] = (t - x_[i]) - y;
      x_[i] = t;
    }
#else
    for (int i = 0; i < 4; ++i) x_[i] += dx[i];
#endif
  }

  real salida() const { return c_[0] * x_[0] + c_[1] * x_[1] + c_[2] * x_[2] + c_[3] * x_[3]; }
  real corriente() const { return x_[0]; }
  real angulo() const { return ang_; }
  const real* estado() const { return x_; }

  // Canales del codificador: fraccion de pulso del angulo actual; B va un
  // cuarto de ciclo atras de A con giro positivo.
  real fraccion() const {
    real f = ang_ * static_cast<real>(pulsos_) / kDosPi;
#ifdef LAB_REAL_FLOAT
    return f - floorf(f);  // floor de un float es exacto: el mismo valor, sin double
#else
    return f - floor(f);
#endif
  }
  int a() const { return fraccion() < static_cast<real>(0.5) ? 1 : 0; }
  int b() const {
    real g = fraccion() - static_cast<real>(0.25);
    if (g < 0) g += 1;
    return g < static_cast<real>(0.5) ? 1 : 0;
  }

 private:
  static constexpr real kDosPi = static_cast<real>(6.283185307179586);
  real ami_[4][4], bu_[4], bf_[4], c_[4];
  real x_[4], comp_[4];
  real cola_[kRetardo];
  unsigned k_ = 0, nd_ = kRetardo;
  uint32_t pulsos_ = motor_gen::kPulsosReferencia;
  real ang_ = 0, cf_ = 0;
  real uPorWm_ = 0, uImax_ = 0;  // Ke / Ka y R imax / Ka
};

}  // namespace lab
