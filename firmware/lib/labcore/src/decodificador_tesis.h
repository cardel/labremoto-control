// Metodo de la tesis (2010, seccion 4.3.2.4.1 y anexo B) para medir la
// velocidad con el codificador incremental:
//  - ContadorFlancos reproduce el bloque C `toto`: cuenta flancos de subida
//    del canal A, muestreado cada Ts, y en cada flanco de subida de la senal
//    de reset entrega la cuenta de la ventana y vuelve a cero.
//  - FlipFlopD es el FFD por software: D = A, reloj = B. Da el sentido.
//  - FiltroSentido es el paso 6 del algoritmo descrito en la tesis: el
//    sentido solo cambia cuando dos muestras seguidas del FFD coinciden.
//  - AjusteVelocidad reproduce el bloque C `coto`: velocidad = cuenta / 5,
//    con signo segun el FFD, y retiene la salida anterior si el sentido es
//    ambiguo (ni 0 ni 1).
// Todo el estado es entero; la velocidad en voltios se calcula al leerla.
#pragma once
#include <stdint.h>
#include "real.h"

namespace lab {

class ContadorFlancos {
 public:
  void reiniciar() { aPrev_ = 0; rPrev_ = 0; cuenta_ = 0; ultimo_ = 0; }
  // a, r: valores muestreados (0 o 1) del canal A y de la senal de reset.
  // Las comparaciones son las de toto: u[2]==1 && u[3]==0, u[0]==1 && u[1]==0.
  void paso(int a, int r) {
    if (r == 1 && rPrev_ == 0) {
      ultimo_ = cuenta_;  // y[1] = u[4]
      cuenta_ = 0;        // y[0] = 0
    } else if (a == 1 && aPrev_ == 0) {
      cuenta_ = cuenta_ + 1;  // y[0] = u[4] + 1, y[1] = u[5]
    }
    aPrev_ = a;
    rPrev_ = r;
  }
  int32_t cuenta() const { return cuenta_; }  // y[0] de toto
  int32_t ultimo() const { return ultimo_; }  // y[1] de toto

 private:
  int aPrev_ = 0, rPrev_ = 0;
  int32_t cuenta_ = 0, ultimo_ = 0;
};

class FlipFlopD {
 public:
  void reiniciar(int q0 = 0) { q_ = q0; bPrev_ = 0; }
  int paso(int a, int b) {
    if (b == 1 && bPrev_ == 0) q_ = a;
    bPrev_ = b;
    return q_;
  }
  int q() const { return q_; }

 private:
  int q_ = 0, bPrev_ = 0;
};

class FiltroSentido {
 public:
  void reiniciar(int s0 = 0) { s_ = s0; qPrev_ = s0; }
  int paso(int q) {
    if (q == qPrev_) s_ = q;
    qPrev_ = q;
    return s_;
  }
  int sentido() const { return s_; }

 private:
  int s_ = 0, qPrev_ = 0;
};

// Salida de coto representada sin perdida: y = cuenta / (signo * 5).
// El divisor 5 es el de la ventana de 10 ms (500 Hz por voltio); con otra
// ventana se fija con fijarDivisor (1 s de ventana da 500).
class AjusteVelocidad {
 public:
  void reiniciar() { cuenta_ = 0; signo_ = 1; }
  void fijarDivisor(int32_t d) { divisor_ = d > 0 ? d : 5; }
  // sentido: salida del FFD (u[0]); cuenta: y[1] de toto (u[1]).
  void paso(int sentido, int32_t cuenta) {
    if (sentido == 0) { cuenta_ = cuenta; signo_ = -1; }
    else if (sentido == 1) { cuenta_ = cuenta; signo_ = 1; }
    // otro valor: ambiguedad, se retiene y[0] = u[2]
  }
  // Misma operacion que coto: u[1]/(-5) o u[1]/(5) en el tipo pedido.
  double voltiosDouble() const {
    return signo_ < 0 ? static_cast<double>(cuenta_) / (-divisor_)
                      : static_cast<double>(cuenta_) / (divisor_);
  }
  real voltios() const {
    return signo_ < 0 ? static_cast<real>(cuenta_) / static_cast<real>(-divisor_)
                      : static_cast<real>(cuenta_) / static_cast<real>(divisor_);
  }
  int32_t cuentaConSigno() const { return signo_ * cuenta_; }

 private:
  int32_t cuenta_ = 0, divisor_ = 5;
  int signo_ = 1;
};

// Generador de la senal de reset (onda cuadrada) muestreada cada Ts.
// r = 1 en la primera mitad de cada periodo. Aritmetica entera en
// microsegundos para que la ventana no derive.
class RelojReset {
 public:
  RelojReset(uint32_t tsUs = 30, uint32_t periodoUs = 10000)
      : tsUs_(tsUs), periodoUs_(periodoUs) {}
  void configurar(uint32_t tsUs, uint32_t periodoUs) { tsUs_ = tsUs; periodoUs_ = periodoUs; }
  int valor(uint64_t k) const {
    uint64_t t = k * tsUs_;
    return (t % periodoUs_) < (periodoUs_ / 2) ? 1 : 0;
  }

 private:
  uint32_t tsUs_, periodoUs_;
};

// Cadena completa de la figura 49: registro de desplazamiento sobre A,
// toto, FFD (con filtro opcional) y coto, en ese orden dentro de cada Ts.
class DecodificadorTesis {
 public:
  void reiniciar() { cont_.reiniciar(); ffd_.reiniciar(); filtro_.reiniciar(); ajuste_.reiniciar(); }
  void usarFiltro(bool f) { usarFiltro_ = f; }
  void fijarDivisor(int32_t d) { ajuste_.fijarDivisor(d); }
  void paso(int a, int b, int r) {
    cont_.paso(a, r);
    int q = ffd_.paso(a, b);
    int s = usarFiltro_ ? filtro_.paso(q) : q;
    ajuste_.paso(s, cont_.ultimo());
  }
  real velocidad() const { return ajuste_.voltios(); }
  double velocidadDouble() const { return ajuste_.voltiosDouble(); }
  const ContadorFlancos& contador() const { return cont_; }
  int sentido() const { return usarFiltro_ ? filtro_.sentido() : ffd_.q(); }

 private:
  ContadorFlancos cont_;
  FlipFlopD ffd_;
  FiltroSentido filtro_;
  AjusteVelocidad ajuste_;
  bool usarFiltro_ = false;
};

}  // namespace lab
