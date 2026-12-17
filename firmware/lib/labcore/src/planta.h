// Modelo del servosistema de la tesis para el modo de prueba (planta
// calculada dentro del microcontrolador) y para la simulacion en el PC.
//
//   G(s) = (b2 s^2 + b1 s + b0) / (s^3 + a2 s^2 + a1 s + a0)       (ec. 7)
//   b2 = 6.027e-15, b1 = 68.42, b0 = 916.1
//   a2 = 6.187, a1 = 50.33, a0 = 188.9
//
// En el texto extraido de la tesis los signos de la ecuacion 7 no se
// imprimieron. Se toman positivos: el denominador queda estable y la ganancia
// en continua b0/a0 = 4.85 V/V coincide con la tabla 4 (1 V produce
// 2340.8 Hz, que con 500 Hz por voltio son 4.68 V). El signo de b1 no se
// puede deducir de la magnitud de la tabla 5; queda como supuesto.
//
// Entrada: voltaje al modulo ES151 [V]. Salida: velocidad en la escala de
// la tesis [V], 500 Hz del canal A por voltio (cuenta por ventana de 10 ms
// dividida entre 5). No linealidades: zona muerta de la entrada en
// |u| < 0.1 V (tabla 4) y, con disturbio x en 1..10, tope de la salida en
// 7.09 * x^-1.13 (ec. 8).
//
// Integracion: forma canonica controlable, Runge-Kutta 4 con la entrada
// retenida durante el paso.
#pragma once
#include <math.h>
#include "real.h"

namespace lab {

struct ModeloServoConfig {
  real b2 = static_cast<real>(6.027e-15), b1 = static_cast<real>(68.42), b0 = static_cast<real>(916.1);
  real a2 = static_cast<real>(6.187), a1 = static_cast<real>(50.33), a0 = static_cast<real>(188.9);
  real zonaMuerta = static_cast<real>(0.1);
  real umin = -10, umax = 10;
  real disturbio = 0;  // 0 sin freno; 1..10 escala del freno de la tesis
};

class ModeloServo {
 public:
  explicit ModeloServo(const ModeloServoConfig& c = ModeloServoConfig()) { configurar(c); }
  void configurar(const ModeloServoConfig& c) { c_ = c; fijarDisturbio(c.disturbio); }
  const ModeloServoConfig& config() const { return c_; }
  // El tope se calcula aqui y no en cada paso: pow() en el ESP32 es caro.
  void fijarDisturbio(real x) {
    c_.disturbio = x;
    tope_ = x >= 1 ? static_cast<real>(7.09 * pow(static_cast<double>(x), -1.13)) : 0;
  }
  void reiniciar() { x_[0] = x_[1] = x_[2] = 0; }

  real entradaEfectiva(real u) const {
    if (u > c_.umax) u = c_.umax;
    if (u < c_.umin) u = c_.umin;
    if (u > -c_.zonaMuerta && u < c_.zonaMuerta) return 0;
    return u;
  }

  // Avanza un paso de h segundos con la entrada u retenida.
  void paso(real u, real h) {
    real v = entradaEfectiva(u);
    real k1[3], k2[3], k3[3], k4[3], t[3];
    deriv(x_, v, k1);
    for (int i = 0; i < 3; ++i) t[i] = x_[i] + h / 2 * k1[i];
    deriv(t, v, k2);
    for (int i = 0; i < 3; ++i) t[i] = x_[i] + h / 2 * k2[i];
    deriv(t, v, k3);
    for (int i = 0; i < 3; ++i) t[i] = x_[i] + h * k3[i];
    deriv(t, v, k4);
    for (int i = 0; i < 3; ++i) x_[i] += h / 6 * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]);
    uEf_ = v;
  }

  // Salida lineal y salida con el tope por disturbio.
  real salidaLineal() const {
    return c_.b0 * x_[0] + c_.b1 * x_[1] + c_.b2 * x_[2];
  }
  real salida() const {
    real y = salidaLineal();
    if (tope_ > 0) {
      if (y > tope_) y = tope_;
      if (y < -tope_) y = -tope_;
    }
    return y;
  }
  const real* estado() const { return x_; }

 private:
  void deriv(const real* x, real u, real* dx) const {
    dx[0] = x[1];
    dx[1] = x[2];
    dx[2] = -c_.a0 * x[0] - c_.a1 * x[1] - c_.a2 * x[2] + u;
  }
  ModeloServoConfig c_;
  real x_[3] = {0, 0, 0};
  real uEf_ = 0, tope_ = 0;
};

// Genera los canales A y B de un codificador a partir de la velocidad en la
// escala de la tesis (500 Hz por voltio). B va 90 grados atrasada respecto a
// A cuando la velocidad es positiva.
class CodificadorVirtual {
 public:
  explicit CodificadorVirtual(real hzPorVoltio = 500) : k_(hzPorVoltio) {}
  void reiniciar() { fase_ = 0; }
  void paso(real velocidad, real h) {
    fase_ += k_ * velocidad * h;
    while (fase_ >= 1) fase_ -= 1;  // fraccion de vuelta en [0, 1)
    while (fase_ < 0) fase_ += 1;
  }
  int a() const { return fase_ < 0.5 ? 1 : 0; }
  int b() const {
    real f = fase_ - static_cast<real>(0.25);
    if (f < 0) f += 1;
    return f < 0.5 ? 1 : 0;
  }

 private:
  real k_;
  real fase_ = 0;
};

}  // namespace lab
