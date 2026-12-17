// Protocolo serie de texto, una orden por linea terminada en '\n' ('\r' se
// ignora). Orden y argumentos separados por espacios; numeros con punto
// decimal. Respuestas: "OK <orden>" o "ERR <motivo>". Muestras: lineas
// "M <t_ms> <ref> <y> <u>". La tabla completa esta en el README.
#pragma once
#include <stddef.h>
#include <stdint.h>
#include "laboratorio.h"

namespace lab {

class Protocolo {
 public:
  static const size_t kMaxLinea = 96;

  // Acumula un caracter. Devuelve true cuando hay una linea completa en
  // linea(); la siguiente llamada empieza una linea nueva.
  bool alimentar(char ch);
  const char* linea() const { return buf_; }

  // Interpreta una linea. Si la orden afecta al lazo, la deja en cmd
  // (tipo != Ninguno). Siempre escribe la respuesta en resp.
  // sombra: copia de la configuracion que mantiene el lado de
  // comunicaciones para contestar ESTADO? sin tocar la tarea de control.
  static bool interpretar(const char* linea, Comando& cmd, ConfigLab& sombra,
                          char* resp, size_t n);

  // "M <t_ms> <ref> <y> <u>\n". Devuelve la longitud escrita.
  // "T trabajo_max_us=<f> vencidos=<n> errores_cuad=<n> muestras_perdidas=<n>"
  static int formatearTiempos(double trabajoMaxUs, uint32_t vencidos, uint32_t erroresCuad,
                              uint32_t perdidas, char* out, size_t n);

  static int formatearMuestra(const Muestra& m, char* out, size_t n);

 private:
  char buf_[kMaxLinea + 1] = {0};
  size_t len_ = 0;
  bool desborde_ = false, lista_ = false;
};

}  // namespace lab
