// GENERADO por scripts/generar_modelo_firmware.py desde web/modelos.json.
// No se edita a mano: se cambia el modelo en src/labremoto/motor.py y se regenera.
//
// Motor DC con freno y carga resonante, ajuste a la ec. (7), p. 37.
// Estados: corriente [A], velocidad del motor [rad/s], torsion del resorte
// [rad] y velocidad del eje de salida [rad/s]. Retencion de orden cero,
// Ts = 30 us, con el par del freno como segunda entrada:
//   x[k+1] = x[k] + (A - I) x[k] + Bu u[k - nd] + Bf Tf[k],  v[k] = C x[k]
#pragma once

namespace lab {
namespace motor_gen {

const unsigned kTsUs = 30;
const double kTs = 3e-05;
const int kOrden = 4;
const double kAmI[4][4] = {
    {-0.029557393094431172, -0.00014111204192993258, 1.2538983470310632e-06, -1.2570270596977966e-11},
    {0.0410689656524039, -2.9648976176410713e-06, -0.017683229011264876, 2.6524856700948514e-07},
    {2.0637163970845802e-08, 9.999990044320966e-07, -2.3271799487467604e-08, -2.9999999767281988e-05},
    {6.634245903548461e-12, 4.810057807747349e-10, 0.0009620120336720213, -1.4430180605984333e-08}};
const double kBu[4] = {0.062917591321054, 0.0013180159549546168, 4.4043488331509647e-10, 1.0608441762578037e-13};
const double kBf[4] = {-7.738936507753911e-05, 1.0913913972539353, 5.456959672376669e-07, 1.749887319363137e-10};
const double kC[4] = {0.0, 0.0, 0.0, 0.3259493234522017};
const unsigned kRetardoMuestras = 2862;
const unsigned kPulsosReferencia = 1024;
// Parametros fisicos (SI) para el limite de corriente y el freno.
const double kR = 8.0;
const double kL = 0.008;
const double kKt = 0.03819718634205488;
const double kKe = 0.03819718634205488;
const double kKa = 17.03097;
const double kJm = 2.748782e-05;
const double kBm = 0.0;
const double kK = 0.4860739;
const double kCs = 0.0;
const double kJl = 0.01515804;
const double kBl = 0.0;
const double kN = 30.0;
const double kImax = 2.0;

}  // namespace motor_gen
}  // namespace lab
