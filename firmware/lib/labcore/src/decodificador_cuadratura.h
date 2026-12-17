// Decodificacion en cuadratura x4 por tabla de transiciones. Se llama en
// cada flanco de A o de B (interrupcion) o en cada muestreo. Una transicion
// en la que cambian A y B a la vez es invalida: se cuenta como error y no
// mueve la posicion, porque indica un pulso perdido.
// Sentido positivo: A adelanta a B (B atrasada), que en la tesis es el giro
// horario y da salida 1 en el FFD.
#pragma once
#include <stdint.h>
#include "real.h"

namespace lab {

class DecodificadorCuadratura {
 public:
  void reiniciar(int a = 0, int b = 0) {
    estado_ = static_cast<uint8_t>((a << 1) | b);
    posicion_ = 0; errores_ = 0; inicioVentana_ = 0; ultimaVentana_ = 0;
  }
  // Seguro dentro de una ISR: solo enteros.
  void flanco(int a, int b) {
    // Orden de los estados en sentido positivo: 00 -> 10 -> 11 -> 01 -> 00
    // (A sube primero). Indice: (anterior << 2) | actual.
    static const int8_t tabla[16] = {
        0, -1, +1, 2,   // 00 -> 00, 01, 10, 11
        +1, 0, 2, -1,   // 01 -> 00, 01, 10, 11
        -1, 2, 0, +1,   // 10 -> 00, 01, 10, 11
        2, +1, -1, 0};  // 11 -> 00, 01, 10, 11
    uint8_t nuevo = static_cast<uint8_t>((a << 1) | b);
    int8_t d = tabla[(estado_ << 2) | nuevo];
    if (d == 2) errores_ = errores_ + 1;
    else posicion_ = posicion_ + d;
    estado_ = nuevo;
  }
  // Cierra la ventana de medida (cada flanco de subida del reset).
  // La posicion se lee una sola vez: la ISR puede cambiarla entre dos lecturas.
  void cerrarVentana() {
    int32_t p = posicion_;
    ultimaVentana_ = p - inicioVentana_;
    inicioVentana_ = p;
  }
  int32_t posicion() const { return posicion_; }
  uint32_t errores() const { return errores_; }
  // Cuentas x4 de la ultima ventana.
  int32_t cuentasVentana() const { return ultimaVentana_; }
  // Misma escala que la tesis: flancos de subida de A por ventana / 5 con
  // la ventana de 10 ms; fijarDivisor cambia el 5 para otra ventana.
  void fijarDivisor(int32_t d) { divisor_ = d > 0 ? d : 5; }
  real velocidad() const {
    return static_cast<real>(ultimaVentana_) / static_cast<real>(4 * divisor_);
  }

 private:
  // Escritos por la ISR y leidos por la tarea de control (mismo nucleo).
  volatile uint8_t estado_ = 0;
  volatile int32_t posicion_ = 0;
  volatile uint32_t errores_ = 0;
  int32_t inicioVentana_ = 0, ultimaVentana_ = 0, divisor_ = 5;
};

}  // namespace lab
