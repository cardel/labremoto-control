#include "protocolo.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

namespace lab {

namespace {

const char* const kModos[] = {"ABIERTO", "VELOCIDAD", "POSICION"};
const char* const kPlantas[] = {"REAL", "SIM"};
const char* const kMedidas[] = {"TESIS", "CUAD", "IDEAL"};
// El Arduino Uno (LAB_SIN_MOTOR) no lleva el motor ni estas ordenes: sus
// cadenas viven en la RAM de 2 KB y le quitarian pila.
#ifndef LAB_SIN_MOTOR
const char* const kModelos[] = {"IDENT", "MOTOR"};
#endif

// Separa la linea en palabras (in situ). Devuelve cuantas hay.
int partir(char* s, char** tok, int max) {
  int n = 0;
  char* p = s;
  while (*p && n < max) {
    while (*p == ' ' || *p == '\t') ++p;
    if (!*p) break;
    tok[n++] = p;
    while (*p && *p != ' ' && *p != '\t') ++p;
    if (*p) *p++ = '\0';
  }
  return n;
}

bool numero(const char* s, real& v) {
  char* fin = nullptr;
  double d = strtod(s, &fin);
  if (fin == s || *fin != '\0') return false;
  v = static_cast<real>(d);
  return true;
}

int buscar(const char* s, const char* const* lista, int n) {
  for (int i = 0; i < n; ++i)
    if (strcmp(s, lista[i]) == 0) return i;
  return -1;
}

}  // namespace

bool Protocolo::alimentar(char ch) {
  if (lista_) { len_ = 0; desborde_ = false; lista_ = false; buf_[0] = '\0'; }
  if (ch == '\r') return false;
  if (ch == '\n') {
    buf_[len_] = '\0';
    lista_ = true;
    if (desborde_) { strcpy(buf_, "#DESBORDE"); }
    return true;
  }
  if (len_ < kMaxLinea) buf_[len_++] = ch;
  else desborde_ = true;
  return false;
}

bool Protocolo::interpretar(const char* linea, Comando& cmd, ConfigLab& s,
                            char* resp, size_t n) {
  cmd = Comando();
  char copia[kMaxLinea + 1];
  strncpy(copia, linea, kMaxLinea);
  copia[kMaxLinea] = '\0';
  char* tok[5];
  int nt = partir(copia, tok, 5);
  if (nt == 0) { snprintf(resp, n, "ERR vacia"); return false; }
  if (strcmp(tok[0], "#DESBORDE") == 0) { snprintf(resp, n, "ERR linea larga"); return false; }
  const char* o = tok[0];

  auto uno = [&](Comando::Tipo t, real& destino) -> bool {
    real v;
    if (nt != 2 || !numero(tok[1], v)) { snprintf(resp, n, "ERR %s espera un numero", o); return false; }
    cmd.tipo = t; cmd.v[0] = v; destino = v;
    snprintf(resp, n, "OK %s", o);
    return true;
  };
  auto bandera = [&](Comando::Tipo t, bool& destino) -> bool {
    if (nt != 2 || (strcmp(tok[1], "0") != 0 && strcmp(tok[1], "1") != 0)) {
      snprintf(resp, n, "ERR %s espera 0 o 1", o); return false;
    }
    cmd.tipo = t; cmd.i = tok[1][0] == '1'; destino = cmd.i != 0;
    snprintf(resp, n, "OK %s", o);
    return true;
  };
  auto opcion = [&](Comando::Tipo t, const char* const* lista, int m, uint8_t& salida) -> bool {
    int i = nt == 2 ? buscar(tok[1], lista, m) : -1;
    if (i < 0) { snprintf(resp, n, "ERR %s opcion desconocida", o); return false; }
    cmd.tipo = t; cmd.i = static_cast<uint8_t>(i); salida = cmd.i;
    snprintf(resp, n, "OK %s %s", o, lista[i]);
    return true;
  };

  if (strcmp(o, "PID") == 0) {
    real k[3];
    if (nt != 4 || !numero(tok[1], k[0]) || !numero(tok[2], k[1]) || !numero(tok[3], k[2])) {
      snprintf(resp, n, "ERR PID espera Kp Ki Kd"); return false;
    }
    cmd.tipo = Comando::Ganancias;
    for (int i = 0; i < 3; ++i) cmd.v[i] = k[i];
    s.pid.kp = k[0]; s.pid.ki = k[1]; s.pid.kd = k[2];
    snprintf(resp, n, "OK PID");
    return true;
  }
  if (strcmp(o, "KP") == 0) return uno(Comando::Kp, s.pid.kp);
  if (strcmp(o, "KI") == 0) return uno(Comando::Ki, s.pid.ki);
  if (strcmp(o, "KD") == 0) return uno(Comando::Kd, s.pid.kd);
  if (strcmp(o, "REF") == 0) {
    real v;
    if (nt != 2 || !numero(tok[1], v) || v < -10 || v > 10) {
      snprintf(resp, n, "ERR REF espera un numero entre -10 y 10"); return false;
    }
    cmd.tipo = Comando::Ref; cmd.v[0] = v; s.ref = v;
    snprintf(resp, n, "OK REF");
    return true;
  }
  if (strcmp(o, "RETARDO") == 0) return uno(Comando::Retardo, s.retardo);
  if (strcmp(o, "ZM") == 0) return uno(Comando::ZonaMuerta, s.pid.zonaMuerta);
  if (strcmp(o, "DIST") == 0) {
    real v;
    if (nt != 2 || !numero(tok[1], v) || v < 0 || v > 10) {
      snprintf(resp, n, "ERR DIST espera un numero entre 0 y 10"); return false;
    }
    cmd.tipo = Comando::Disturbio; cmd.v[0] = v; s.disturbio = v;
    snprintf(resp, n, "OK DIST");
    return true;
  }
  if (strcmp(o, "MUESTRA") == 0) {
    real v;
    if (nt != 2 || !numero(tok[1], v) || v < 1 || v > 1000) {
      snprintf(resp, n, "ERR MUESTRA espera milisegundos entre 1 y 1000"); return false;
    }
    cmd.tipo = Comando::PeriodoMuestra; cmd.v[0] = v;
    s.periodoMuestraUs = static_cast<uint32_t>(v * 1000);
    snprintf(resp, n, "OK MUESTRA");
    return true;
  }
  if (strcmp(o, "MODO") == 0) {
    uint8_t i; if (!opcion(Comando::FijarModo, kModos, 3, i)) return false;
    s.modo = static_cast<Modo>(i); return true;
  }
  if (strcmp(o, "PLANTA") == 0) {
    uint8_t i; if (!opcion(Comando::FijarPlanta, kPlantas, 2, i)) return false;
    s.planta = static_cast<Planta>(i); return true;
  }
  if (strcmp(o, "MEDIDA") == 0) {
    uint8_t i; if (!opcion(Comando::FijarMedida, kMedidas, 3, i)) return false;
    s.medida = static_cast<Medida>(i); return true;
  }
#ifndef LAB_SIN_MOTOR
  if (strcmp(o, "MODELO") == 0) {
    uint8_t i; if (!opcion(Comando::FijarModeloSim, kModelos, 2, i)) return false;
    s.modeloSim = static_cast<ModeloSim>(i); return true;
  }
  if (strcmp(o, "RETMOTOR") == 0) return bandera(Comando::RetardoMotor, s.retardoMotor);
  if (strcmp(o, "PPR") == 0) {
    real v;
    if (nt != 2 || !numero(tok[1], v) || v < 1 || v > 4096 || v != static_cast<real>(static_cast<int>(v))) {
      snprintf(resp, n, "ERR PPR espera 1 a 4096"); return false;
    }
    cmd.tipo = Comando::Pulsos; cmd.v[0] = v; s.pulsosVuelta = static_cast<uint32_t>(v);
    snprintf(resp, n, "OK PPR");
    return true;
  }
#endif
  if (strcmp(o, "FILTRO") == 0) return bandera(Comando::Filtro, s.filtroSentido);
  if (strcmp(o, "AW") == 0) return bandera(Comando::Antisaturacion, s.pid.antisaturacion);
  if (strcmp(o, "INICIO") == 0 && nt == 1) { cmd.tipo = Comando::Inicio; snprintf(resp, n, "OK INICIO"); return true; }
  if (strcmp(o, "PARO") == 0 && nt == 1) { cmd.tipo = Comando::Paro; snprintf(resp, n, "OK PARO"); return true; }
  if (strcmp(o, "TIEMPOS?") == 0 && nt == 1) {
    // La respuesta la arma quien tiene los contadores (main).
    cmd.tipo = Comando::Tiempos; resp[0] = '\0';
    return true;
  }
  if (strcmp(o, "ESTADO?") == 0 && nt == 1) {
    int k = snprintf(resp, n,
             "E modo=%s planta=%s medida=%s kp=%g ki=%g kd=%g ref=%g retardo=%g "
             "ts_us=%u muestra_ms=%g filtro=%d aw=%d zm=%g dist=%g",
             kModos[static_cast<int>(s.modo)], kPlantas[static_cast<int>(s.planta)],
             kMedidas[static_cast<int>(s.medida)], static_cast<double>(s.pid.kp),
             static_cast<double>(s.pid.ki), static_cast<double>(s.pid.kd),
             static_cast<double>(s.ref), static_cast<double>(s.retardo),
             static_cast<unsigned>(s.tsUs), s.periodoMuestraUs / 1000.0,
             s.filtroSentido ? 1 : 0, s.pid.antisaturacion ? 1 : 0,
             static_cast<double>(s.pid.zonaMuerta), static_cast<double>(s.disturbio));
#ifndef LAB_SIN_MOTOR
    if (k > 0 && static_cast<size_t>(k) < n)
      snprintf(resp + k, n - k, " sim=%s ppr=%u", kModelos[static_cast<int>(s.modeloSim)],
               static_cast<unsigned>(s.pulsosVuelta));
#else
    (void)k;
#endif
    return true;
  }
  snprintf(resp, n, "ERR orden desconocida: %s", o);
  return false;
}

int Protocolo::formatearTiempos(double trabajoMaxUs, uint32_t vencidos, uint32_t erroresCuad,
                                uint32_t perdidas, char* out, size_t n) {
  return snprintf(out, n, "T trabajo_max_us=%.3f vencidos=%u errores_cuad=%u muestras_perdidas=%u",
                  trabajoMaxUs, static_cast<unsigned>(vencidos), static_cast<unsigned>(erroresCuad),
                  static_cast<unsigned>(perdidas));
}

int Protocolo::formatearMuestra(const Muestra& m, char* out, size_t n) {
  return snprintf(out, n, "M %.2f %.5f %.5f %.5f\n", m.tUs / 1000.0,
                  static_cast<double>(m.ref), static_cast<double>(m.y),
                  static_cast<double>(m.u));
}

}  // namespace lab
