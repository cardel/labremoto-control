// Modelo del servosistema de la tesis para el modo de prueba (planta
// calculada dentro del microcontrolador) y para la simulacion en el PC.
//
//   G(s) = (6.027e-15 s^2 - 68.42 s + 916.1) / (s^3 + 6.187 s^2 + 50.33 s + 188.9)
//
// ecuacion (7), p. 37 de la tesis, con el termino en s negativo como en la
// imagen de la pagina. Los coeficientes discretos (retencion de orden cero,
// Ts = 30 us) vienen de modelo_servo_generado.h, que se genera desde
// web/modelos.json: el paquete Python, la pagina web y este firmware usan la
// misma realizacion.
//
// Entrada: voltaje al modulo ES151 [V]. Salida: velocidad en la escala de
// la tesis [V], 500 Hz del canal A por voltio (cuenta por ventana de 10 ms
// dividida entre 5). No linealidades como en src/labremoto: zona muerta de
// la entrada en |u| < 0.1 V (p. 35), saturacion de la entrada en 1.8 V y
// -1.9 V (tabla 4) y, con disturbio x en 1..10, tope de la salida en
// 7.09 * x^-1.13 (ec. 8).
//
// Paso: x += (A - I) x + B u. La forma incremental conserva la dinamica en
// float, donde los elementos de la diagonal de A redondean a 1; en float la
// suma ademas va compensada.
#pragma once
#include <math.h>
#include "real.h"
#include "modelo_servo_generado.h"

namespace lab {

struct ModeloServoConfig {
  real zonaMuerta = static_cast<real>(servo_gen::kZonaMuerta);
  real umin = static_cast<real>(servo_gen::kSatMin), umax = static_cast<real>(servo_gen::kSatMax);
  real disturbio = 0;  // 0 sin freno; hasta 10 en la escala del freno de la tesis
};

class ModeloServo {
 public:
  static const unsigned kTsUs = servo_gen::kTsUs;  // periodo para el que vale el modelo

  explicit ModeloServo(const ModeloServoConfig& c = ModeloServoConfig()) {
    for (int i = 0; i < 3; ++i) {
      for (int j = 0; j < 3; ++j) ami_[i][j] = static_cast<real>(servo_gen::kAmI[i][j]);
      b_[i] = static_cast<real>(servo_gen::kB[i]);
      c_v_[i] = static_cast<real>(servo_gen::kC[i]);
    }
    d_ = static_cast<real>(servo_gen::kD);
    configurar(c);
  }
  void configurar(const ModeloServoConfig& c) { c_ = c; fijarDisturbio(c.disturbio); }
  const ModeloServoConfig& config() const { return c_; }
  // El tope se calcula aqui y no en cada paso: pow() en el ESP32 es caro.
  void fijarDisturbio(real x) {
    c_.disturbio = x;
    tope_ = x > 0 ? static_cast<real>(servo_gen::kDistCoef *
                                       pow(static_cast<double>(x), servo_gen::kDistExp))
                   : 0;
  }
  void reiniciar() {
    for (int i = 0; i < 3; ++i) x_[i] = comp_[i] = 0;
    uEf_ = 0;
  }

  // Misma estatica que modelos.no_linealidad_servo: zona muerta y despues
  // saturacion.
  real entradaEfectiva(real u) const {
    if (u > -c_.zonaMuerta && u < c_.zonaMuerta) return 0;
    if (u > c_.umax) u = c_.umax;
    if (u < c_.umin) u = c_.umin;
    return u;
  }

  // Avanza un periodo kTsUs con la entrada u retenida.
  void paso(real u) {
    real v = entradaEfectiva(u);
    real dx[3];
    for (int i = 0; i < 3; ++i) {
      real acc = b_[i] * v;
      for (int j = 0; j < 3; ++j) acc += ami_[i][j] * x_[j];
      dx[i] = acc;
    }
#ifdef LAB_REAL_FLOAT
    // Suma compensada (Kahan): el incremento por paso es del orden de 1e-4
    // del estado y en float se perderian sus ultimas cifras.
    for (int i = 0; i < 3; ++i) {
      real y = dx[i] - comp_[i];
      real t = x_[i] + y;
      comp_[i] = (t - x_[i]) - y;
      x_[i] = t;
    }
#else
    for (int i = 0; i < 3; ++i) x_[i] += dx[i];
#endif
    uEf_ = v;
  }

  // Salida lineal y salida con el tope por disturbio. La entrada directa D
  // usa la entrada ya retenida, como PlantaSimulada._velocidad.
  real salidaLineal() const {
    return d_ * uEf_ + c_v_[0] * x_[0] + c_v_[1] * x_[1] + c_v_[2] * x_[2];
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
  ModeloServoConfig c_;
  real ami_[3][3], b_[3], c_v_[3], d_;
  real x_[3] = {0, 0, 0}, comp_[3] = {0, 0, 0};
  real uEf_ = 0, tope_ = 0;
};

// Genera los canales A y B de un codificador a partir de la velocidad en la
// escala de la tesis (500 Hz por voltio). B va 90 grados atrasada respecto a
// A cuando la velocidad es positiva.
class CodificadorVirtual {
 public:
  explicit CodificadorVirtual(real hzPorVoltio = 500) : k_(hzPorVoltio) {}
  void reiniciar() { fase_ = 0; }
  // Con otro codificador cambia la frecuencia por voltio: 500 * pulsos / 1024.
  void fijarHzPorVoltio(real k) { k_ = k; }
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
