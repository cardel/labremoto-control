// Composicion del lazo: medida (metodo de la tesis, cuadratura o ideal),
// integrador de posicion, PID o lazo abierto, y planta simulada opcional.
// No conoce el hardware: recibe los niveles de A y B y devuelve el voltaje
// que hay que escribir en el DAC. Se llama una vez por periodo Ts.
#pragma once
#include <stdint.h>
#include "real.h"
#include "decodificador_tesis.h"
#include "decodificador_cuadratura.h"
#include "pid.h"
#include "planta.h"

namespace lab {

enum class Modo : uint8_t { Abierto, Velocidad, Posicion };
enum class Planta : uint8_t { Real, Simulada };
enum class Medida : uint8_t { Tesis, Cuadratura, Ideal };

struct ConfigLab {
  uint32_t tsUs = 30;              // tesis, tabla 10
  uint32_t periodoResetUs = 10000; // 100 Hz, seccion 4.3.2.4.1
  uint32_t periodoMuestraUs = 10000;
  real ref = 0;
  real retardo = 0;                // s; la referencia vale 0 antes
  Modo modo = Modo::Velocidad;
  Planta planta = Planta::Simulada;
  Medida medida = Medida::Tesis;
  bool filtroSentido = false;
  PidConfig pid;
  real disturbio = 0;
};

struct Muestra {
  uint64_t tUs;
  real ref, y, u;
};

struct Comando {
  enum Tipo : uint8_t {
    Ninguno, Ganancias, Kp, Ki, Kd, Ref, Retardo, FijarModo, FijarPlanta,
    FijarMedida, Filtro, Antisaturacion, ZonaMuerta, Disturbio, PeriodoMuestra,
    Inicio, Paro, Tiempos
  } tipo = Ninguno;
  real v[3] = {0, 0, 0};
  uint8_t i = 0;
};

class Laboratorio {
 public:
  Laboratorio() { configurar(ConfigLab()); }
  void configurar(const ConfigLab& c);
  const ConfigLab& config() const { return c_; }
  void aplicar(const Comando& cmd);

  void iniciar();
  void parar() { corriendo_ = false; u_ = 0; }
  bool corriendo() const { return corriendo_; }

  // Un periodo Ts. aHw, bHw: niveles del codificador real (se ignoran con
  // la planta simulada). Devuelve el voltaje para el DAC.
  real paso(int aHw, int bHw);
  // Llamado desde la ISR de flancos con medida en cuadratura y planta real.
  void flancoIsr(int a, int b) { cuad_.flanco(a, b); }

  // Hay una muestra nueva tras el ultimo paso().
  bool hayMuestra() const { return hayMuestra_; }
  Muestra muestra() const { return m_; }

  uint64_t ticks() const { return k_; }
  real y() const { return y_; }
  real u() const { return u_; }
  uint32_t erroresCuadratura() const { return cuad_.errores(); }
  const ModeloServo& modelo() const { return modelo_; }

 private:
  ConfigLab c_;
  Pid pid_;
  ModeloServo modelo_;
  CodificadorVirtual codVirtual_;
  DecodificadorTesis tesis_;
  DecodificadorCuadratura cuad_;
  RelojReset reloj_;
  bool corriendo_ = false, hayMuestra_ = false;
  int rPrev_ = 0;
  uint64_t k_ = 0, proximaMuestraUs_ = 0, retardoUs_ = 0;
  real pos_ = 0, y_ = 0, u_ = 0, ts_ = static_cast<real>(30e-6);
  Muestra m_{0, 0, 0, 0};
};

}  // namespace lab
