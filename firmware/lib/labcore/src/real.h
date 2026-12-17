// Tipo numerico del lazo de control.
// En el PC (pruebas y simulacion) es double; en el ESP32 se compila con
// LAB_REAL_FLOAT, porque la FPU del ESP32 solo opera en precision simple y
// el double se emula por software.
#pragma once

namespace lab {
#ifdef LAB_REAL_FLOAT
typedef float real;
#else
typedef double real;
#endif
}  // namespace lab
