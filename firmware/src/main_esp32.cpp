// Firmware del ESP32 para el laboratorio remoto de control.
//
// Reparto entre nucleos:
//  - Nucleo 1: tarea de control de maxima prioridad que espera activamente
//    cada Ts = 30 us (periodo de la tesis), lee A y B, llama a
//    Laboratorio::paso() y escribe el DAC. Con medida en cuadratura, la ISR
//    de flancos de A y B tambien corre en este nucleo. El lazo usa float: el
//    ESP32 no permite la FPU dentro de una ISR, por eso el control va en una
//    tarea y la ISR solo hace aritmetica entera.
//  - Nucleo 0: tarea serie. Lee ordenes, contesta, y envia las muestras que
//    la tarea de control deja en una cola sin bloqueo.
#include <Arduino.h>
#include <esp_timer.h>
#include <soc/gpio_reg.h>

#include "cola.h"
#include "laboratorio.h"
#include "protocolo.h"

// Pines propuestos (ver README).
static const int PIN_A = 34;       // canal A del codificador (solo entrada)
static const int PIN_B = 35;       // canal B
static const int PIN_DAC = 25;     // DAC1, 8 bits, 0..3.3 V -> etapa a +-10 V
static const int PIN_HABILITA = 26;  // rele o habilitacion del modulo ES151
static const int PIN_LED = 2;

static lab::Laboratorio laboratorio;
static lab::ColaSpsc<lab::Muestra, 64> colaMuestras;
static lab::ColaSpsc<lab::Comando, 16> colaOrdenes;

// Contadores que lee la tarea serie.
static volatile uint32_t trabajoMaxCiclos = 0;
static volatile uint32_t vencidos = 0;
static volatile bool pedirReinicioTiempos = false;

static inline int leerA() { return (REG_READ(GPIO_IN1_REG) >> (PIN_A - 32)) & 1; }
static inline int leerB() { return (REG_READ(GPIO_IN1_REG) >> (PIN_B - 32)) & 1; }

static void IRAM_ATTR isrCodificador() {
  uint32_t in = REG_READ(GPIO_IN1_REG);
  laboratorio.flancoIsr((in >> (PIN_A - 32)) & 1, (in >> (PIN_B - 32)) & 1);
}

static void escribirDac(float u) {
  // 0..255 sobre -10..+10 V; la etapa analogica hace el desplazamiento.
  float c = (u + 10.0f) * (255.0f / 20.0f);
  if (c < 0) c = 0;
  if (c > 255) c = 255;
  dacWrite(PIN_DAC, static_cast<uint8_t>(c + 0.5f));
}

static void actualizarIsr(bool &activa) {
  const lab::ConfigLab &c = laboratorio.config();
  bool quiere = c.medida == lab::Medida::Cuadratura && c.planta == lab::Planta::Real;
  if (quiere && !activa) {
    attachInterrupt(digitalPinToInterrupt(PIN_A), isrCodificador, CHANGE);
    attachInterrupt(digitalPinToInterrupt(PIN_B), isrCodificador, CHANGE);
  } else if (!quiere && activa) {
    detachInterrupt(digitalPinToInterrupt(PIN_A));
    detachInterrupt(digitalPinToInterrupt(PIN_B));
  }
  activa = quiere;
}

static void tareaControl(void *) {
  bool isrActiva = false;
  const int64_t ts = laboratorio.config().tsUs;
  int64_t siguiente = esp_timer_get_time() + ts;
  for (;;) {
    while (esp_timer_get_time() < siguiente) {
    }
    uint32_t c0 = esp_cpu_get_cycle_count();

    lab::Comando cmd;
    while (colaOrdenes.sacar(cmd)) {
      laboratorio.aplicar(cmd);
      actualizarIsr(isrActiva);
      if (cmd.tipo == lab::Comando::Inicio) { trabajoMaxCiclos = 0; vencidos = 0; }
    }

    float u = laboratorio.paso(leerA(), leerB());
    if (laboratorio.config().planta == lab::Planta::Real) {
      escribirDac(laboratorio.corriendo() ? u : 0.0f);
      digitalWrite(PIN_HABILITA, laboratorio.corriendo() ? HIGH : LOW);
    }
    if (laboratorio.hayMuestra()) colaMuestras.poner(laboratorio.muestra());

    uint32_t dc = esp_cpu_get_cycle_count() - c0;
    if (dc > trabajoMaxCiclos) trabajoMaxCiclos = dc;
    siguiente += ts;
    int64_t ahora = esp_timer_get_time();
    if (ahora > siguiente) {  // plazo vencido: se cuenta y se resincroniza
      vencidos = vencidos + 1;
      siguiente = ahora + ts;
    }
  }
}

static void tareaSerie(void *) {
  lab::Protocolo proto;
  lab::ConfigLab sombra = laboratorio.config();
  char resp[200], linea[96];
  for (;;) {
    while (Serial.available() > 0) {
      if (!proto.alimentar(static_cast<char>(Serial.read()))) continue;
      lab::Comando cmd;
      lab::Protocolo::interpretar(proto.linea(), cmd, sombra, resp, sizeof resp);
      if (cmd.tipo == lab::Comando::Tiempos) {
        lab::Protocolo::formatearTiempos(trabajoMaxCiclos / (double)getCpuFrequencyMhz(), vencidos,
                                         laboratorio.erroresCuadratura(), colaMuestras.perdidas(),
                                         resp, sizeof resp);
      } else if (cmd.tipo != lab::Comando::Ninguno && !colaOrdenes.poner(cmd)) {
        snprintf(resp, sizeof resp, "ERR cola de ordenes llena");
      }
      Serial.println(resp);
    }
    lab::Muestra m;
    while (colaMuestras.sacar(m)) {
      int n = lab::Protocolo::formatearMuestra(m, linea, sizeof linea);
      Serial.write(reinterpret_cast<const uint8_t *>(linea), n);
    }
    vTaskDelay(1);
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_A, INPUT);  // GPIO34/35 no tienen pull-up interno: resistencia externa
  pinMode(PIN_B, INPUT);
  pinMode(PIN_HABILITA, OUTPUT);
  digitalWrite(PIN_HABILITA, LOW);
  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_LED, HIGH);
  escribirDac(0);
  Serial.println("LISTO labremoto-control esp32");
  xTaskCreatePinnedToCore(tareaSerie, "serie", 4096, nullptr, 5, nullptr, 0);
  xTaskCreatePinnedToCore(tareaControl, "control", 4096, nullptr, configMAX_PRIORITIES - 1,
                          nullptr, 1);
}

void loop() { vTaskDelete(nullptr); }
