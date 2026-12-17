// Nivel 1 de simulacion: el firmware compilado para el PC. Habla el mismo
// protocolo que el ESP32 por la entrada y salida estandar, o por un
// pseudo-terminal (--pty) que se abre como si fuera el puerto serie.
//
//   program                 stdin/stdout, tiempo simulado tan rapido como
//                           se lean las muestras
//   program --pty           crea un pty, escribe su ruta en stderr
//   program --tiempo-real   avanza al ritmo del reloj de pared
//
// La planta es siempre la simulada (no hay hardware): PLANTA REAL se acepta
// pero el lazo sigue con A = B = 0.
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>

#include "laboratorio.h"
#include "protocolo.h"

namespace {

int fdEnt = 0, fdSal = 1;

void escribir(const char* s, size_t n) {
  while (n > 0) {
    ssize_t w = write(fdSal, s, n);
    if (w <= 0) exit(0);
    s += w;
    n -= static_cast<size_t>(w);
  }
}

double ahora() {
  timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  return ts.tv_sec + ts.tv_nsec * 1e-9;
}

}  // namespace

int main(int argc, char** argv) {
  bool usarPty = false, tiempoReal = false;
  for (int i = 1; i < argc; ++i) {
    if (strcmp(argv[i], "--pty") == 0) usarPty = true;
    else if (strcmp(argv[i], "--tiempo-real") == 0) tiempoReal = true;
    else { fprintf(stderr, "uso: %s [--pty] [--tiempo-real]\n", argv[0]); return 2; }
  }
  if (usarPty) {
    int m = posix_openpt(O_RDWR | O_NOCTTY);
    if (m < 0 || grantpt(m) != 0 || unlockpt(m) != 0) { perror("pty"); return 1; }
    termios t;
    if (tcgetattr(m, &t) == 0) { cfmakeraw(&t); tcsetattr(m, TCSANOW, &t); }
    fprintf(stderr, "PTY %s\n", ptsname(m));
    fflush(stderr);
    fdEnt = fdSal = m;
  }

  lab::Laboratorio laboratorio;
  lab::ConfigLab sombra = laboratorio.config();
  lab::Protocolo proto;
  char resp[256], linea[96];
  escribir("LISTO labremoto-control sim\n", 28);

  const uint32_t ticksPorBloque = 1000 / laboratorio.config().tsUs + 1;  // ~1 ms simulado
  double t0 = ahora();
  uint64_t ticks0 = 0;
  char buf[256];
  double trabajoMax = 0;  // s, peor paso() medido en el PC
  for (;;) {
    // Ordenes pendientes. Si el lazo esta parado se espera sin gastar CPU.
    pollfd p{fdEnt, POLLIN, 0};
    int listo = poll(&p, 1, laboratorio.corriendo() ? 0 : 50);
    if (listo > 0 && (p.revents & (POLLIN | POLLHUP))) {
      ssize_t r = read(fdEnt, buf, sizeof buf);
      if (r <= 0) {
        if (usarPty) { usleep(10000); continue; }  // sin cliente aun
        return 0;  // EOF en stdin
      }
      for (ssize_t i = 0; i < r; ++i) {
        if (!proto.alimentar(buf[i])) continue;
        lab::Comando cmd;
        lab::Protocolo::interpretar(proto.linea(), cmd, sombra, resp, sizeof resp);
        if (cmd.tipo != lab::Comando::Ninguno) laboratorio.aplicar(cmd);
        if (cmd.tipo == lab::Comando::Inicio) { t0 = ahora(); ticks0 = 0; trabajoMax = 0; }
        if (cmd.tipo == lab::Comando::Tiempos)
          lab::Protocolo::formatearTiempos(trabajoMax * 1e6, 0, laboratorio.erroresCuadratura(), 0,
                                           resp, sizeof resp);
        size_t n = strlen(resp);
        resp[n] = '\n';
        escribir(resp, n + 1);
      }
    }
    if (!laboratorio.corriendo()) continue;
    for (uint32_t i = 0; i < ticksPorBloque; ++i) {
      double a = ahora();
      laboratorio.paso(0, 0);
      double d = ahora() - a;
      if (d > trabajoMax) trabajoMax = d;
      if (laboratorio.hayMuestra()) {
        int n = lab::Protocolo::formatearMuestra(laboratorio.muestra(), linea, sizeof linea);
        escribir(linea, static_cast<size_t>(n));
      }
    }
    if (tiempoReal) {
      ticks0 += ticksPorBloque;
      double objetivo = t0 + ticks0 * laboratorio.config().tsUs * 1e-6;
      double falta = objetivo - ahora();
      if (falta > 0) usleep(static_cast<useconds_t>(falta * 1e6));
    }
  }
}
