// PID discreto en forma paralela, con las ganancias independientes Kp, Ki y
// Kd que usaba el bloque PID de Scicos en la tesis:
//   e[k] = r[k] - y[k]
//   I[k] = I[k-1] + Ki*Ts*e[k]          (Euler hacia atras)
//   D[k] = Kd*(e[k] - e[k-1])/Ts
//   v[k] = Kp*e[k] + I[k] + D[k]
//   u[k] = sat(v[k] + compensacion de zona muerta)
// Antisaturacion opcional por integracion condicional: si la salida esta
// saturada y el error empuja en el mismo sentido, I no se actualiza.
#pragma once
#include "real.h"

namespace lab {

struct PidConfig {
  real kp = static_cast<real>(0.03);  // tesis, seccion 5.4
  real ki = static_cast<real>(0.25);
  real kd = 0;
  real ts = static_cast<real>(30e-6);  // tesis, tabla 10: 30 us
  real umin = -10, umax = 10;          // rango de la NI-6229
  bool antisaturacion = false;          // el bloque de Scicos no la tenia
  real zonaMuerta = 0;                  // compensacion: se suma con el signo de v
};

class Pid {
 public:
  explicit Pid(const PidConfig& c = PidConfig()) : c_(c) {}
  void configurar(const PidConfig& c) { c_ = c; }
  const PidConfig& config() const { return c_; }
  void reiniciar() { integral_ = 0; ePrev_ = 0; primero_ = true; u_ = 0; }

  real paso(real ref, real y) {
    real e = ref - y;
    real d = 0;
    if (!primero_ && c_.kd != 0) d = c_.kd * (e - ePrev_) / c_.ts;
    primero_ = false;
    ePrev_ = e;
    real iNueva = integral_ + c_.ki * c_.ts * e;
    real v = c_.kp * e + iNueva + d;
    if (c_.zonaMuerta != 0) {
      if (v > 0) v += c_.zonaMuerta;
      else if (v < 0) v -= c_.zonaMuerta;
    }
    real u = v;
    bool satAlta = false, satBaja = false;
    if (u > c_.umax) { u = c_.umax; satAlta = true; }
    if (u < c_.umin) { u = c_.umin; satBaja = true; }
    bool congelar = c_.antisaturacion && ((satAlta && e > 0) || (satBaja && e < 0));
    if (!congelar) integral_ = iNueva;
    u_ = u;
    return u;
  }
  real integral() const { return integral_; }
  real salida() const { return u_; }

 private:
  PidConfig c_;
  real integral_ = 0, ePrev_ = 0, u_ = 0;
  bool primero_ = true;
};

}  // namespace lab
