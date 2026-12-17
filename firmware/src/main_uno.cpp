// Firmware para Arduino Uno (ATmega328P a 16 MHz), pensado para el
// simulador AVR8js de la pagina web, donde una planta en JavaScript cierra
// el lazo por los pines. Usa la misma lib/labcore que el ESP32.
//
// Diferencias con el ESP32, impuestas por el microcontrolador:
//  - Ts = 1 ms en vez de 30 us. El ATmega328P no tiene unidad de punto
//    flotante: un paso del lazo en float con aritmetica de 64 bits para el
//    tiempo cuesta del orden de cien microsegundos (se mide con TIEMPOS?).
//  - Medida en cuadratura con las interrupciones INT0 (pin 2, canal A) e
//    INT1 (pin 3, canal B). El metodo de la tesis muestrea A en cada Ts y a
//    1 ms perderia flancos.
//  - La planta es siempre la externa: el modelo discreto de lib/labcore
//    vale solo con Ts = 30 us.
//  - Salida: PWM de 10 bits del Timer1 en el pin 9 (OC1A), 15.6 kHz. El
//    ciclo util d en [0, 1] representa u = 20 d - 10 V; un filtro RC y un
//    amplificador darian el +-10 V del modulo ES151.
//
// Arranca solo con el experimento de la seccion 5.4 (Kp 0.03, Ki 0.25,
// escalon de 1 V) y acepta las ordenes del protocolo serie a 115200 baudios.
#include <Arduino.h>

#include "laboratorio.h"
#include "protocolo.h"

namespace {

lab::Laboratorio laboratorio;
lab::ConfigLab sombra;
lab::Protocolo proto;
char resp[160];
char linea[48];
uint32_t vencidos = 0;
uint32_t trabajoMaxUs = 0;

void isrCodificador() {
  const uint8_t p = PIND;
  laboratorio.flancoIsr((p >> 2) & 1, (p >> 3) & 1);
}

void escribirPwm(lab::real u) {
  if (u > 10) u = 10;
  if (u < -10) u = -10;
  OCR1A = static_cast<uint16_t>((u + 10) * (1023.0f / 20.0f) + 0.5f);
}

void responder() {
  Serial.write(resp, strlen(resp));
  Serial.write('\n');
}

}  // namespace

void setup() {
  Serial.begin(115200);
  pinMode(2, INPUT);
  pinMode(3, INPUT);
  pinMode(9, OUTPUT);
  // Timer1: PWM rapido de 10 bits (modo 7), salida no invertida en OC1A,
  // sin preescalador.
  TCCR1A = _BV(COM1A1) | _BV(WGM11) | _BV(WGM10);
  TCCR1B = _BV(WGM12) | _BV(CS10);
  escribirPwm(0);

  lab::ConfigLab c;
  c.tsUs = 1000;
  c.periodoResetUs = 10000;  // ventana de 100 Hz, como en la tesis
  c.periodoMuestraUs = 20000;
  c.planta = lab::Planta::Real;
  c.medida = lab::Medida::Cuadratura;
  c.modo = lab::Modo::Velocidad;
  c.ref = 1;
  laboratorio.configurar(c);
  sombra = laboratorio.config();
  attachInterrupt(digitalPinToInterrupt(2), isrCodificador, CHANGE);
  attachInterrupt(digitalPinToInterrupt(3), isrCodificador, CHANGE);
  Serial.println(F("LISTO labremoto-control uno"));
  laboratorio.iniciar();
}

void loop() {
  static uint32_t proximo = micros();
  while (Serial.available() > 0) {
    if (!proto.alimentar(static_cast<char>(Serial.read()))) continue;
    lab::Comando cmd;
    lab::Protocolo::interpretar(proto.linea(), cmd, sombra, resp, sizeof resp);
    if (cmd.tipo != lab::Comando::Ninguno) laboratorio.aplicar(cmd);
    if (cmd.tipo == lab::Comando::Inicio) { vencidos = 0; trabajoMaxUs = 0; }
    if (cmd.tipo == lab::Comando::Paro) escribirPwm(0);
    if (cmd.tipo == lab::Comando::Tiempos)
      lab::Protocolo::formatearTiempos(trabajoMaxUs, vencidos, laboratorio.erroresCuadratura(), 0,
                                       resp, sizeof resp);
    responder();
  }
  const uint32_t ahora = micros();
  if (static_cast<int32_t>(ahora - proximo) < 0) return;
  proximo += laboratorio.config().tsUs;
  if (static_cast<int32_t>(micros() - proximo) >= 0) ++vencidos;
  if (!laboratorio.corriendo()) return;
  const lab::real u = laboratorio.paso(0, 0);
  escribirPwm(u);
  const uint32_t trabajo = micros() - ahora;
  if (trabajo > trabajoMaxUs) trabajoMaxUs = trabajo;
  if (laboratorio.hayMuestra()) {
    int n = lab::Protocolo::formatearMuestra(laboratorio.muestra(), linea, sizeof linea);
    if (n > 0) Serial.write(linea, static_cast<size_t>(n < static_cast<int>(sizeof linea) ? n : sizeof linea - 1));
  }
}
