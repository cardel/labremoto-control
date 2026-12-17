// GENERADO por scripts/generar_modelo_firmware.py desde web/modelos.json.
// No se edita a mano: se cambia el modelo en src/labremoto y se regenera.
//
// Servo, ecuacion (7) de la tesis, p. 37, ec. (7):
//   num = [6.027e-15, -68.42, 916.1]
//   den = [1.0, 6.187, 50.33, 188.9]
// Realizacion equilibrada y discretizada con retencion de orden cero
// (ModeloDiscreto.desde_continuo), Ts = 30 us:
//   x[k+1] = x[k] + (A - I) x[k] + B u[k],  y[k] = C x[k] + D u[k]
#pragma once

namespace lab {
namespace servo_gen {

const unsigned kTsUs = 30;
const int kOrden = 3;
const double kAmI[3][3] = {
    {-0.00018561542207717885, -0.0001887306088427651, -0.00017707731449444615},
    {0.00023997772636621609, -2.2647948738629964e-08, -2.124993516595692e-08},
    {1.4399109058986164e-08, 0.00011999999909407655, -8.499867476530198e-13}};
const double kB[3] = {7.499303948944253e-06, 8.999443161866351e-10, 3.599832949047892e-14};
const double kC[3] = {0.0, -34.21, 114.5125};
const double kD = 0.0;
const double kZonaMuerta = 0.1;    // p. 35
const double kSatMin = -1.9, kSatMax = 1.8;  // tabla 4
const double kDistCoef = 7.09, kDistExp = -1.13;  // ec. (8)

}  // namespace servo_gen
}  // namespace lab
