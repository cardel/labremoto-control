// Arduino Uno simulado con AVR8js y servo simulado en JavaScript, unidos por
// los pines como en el banco de la tesis:
//   pin 9 (PB1, OC1A)  PWM de 10 bits del firmware -> filtro RC de 5 ms ->
//                      u = 20 d - 10 V -> planta simulada
//   pin 2 (PD2, INT0)  canal A del codificador
//   pin 3 (PD3, INT1)  canal B, 90 grados atrasado con velocidad positiva
// La planta es el motor DC con freno (web/sim.js, crearMotor), cuyo
// codificador de 1024 pulsos por vuelta genera A y B desde el ángulo del eje
// de salida, o el modelo identificado de la ec. (7) con un codificador de
// 500 Hz por voltio (opciones.modelo = "ident"). Avanza cada 30 us (480
// ciclos de 16 MHz), el periodo de web/modelos.json. Funciona en el
// navegador y en node.
(function (raiz) {
  "use strict";

  var F_CPU = 16e6;

  // Intel HEX -> memoria de programa.
  function cargarHex(texto, bytes) {
    var base = 0;
    texto.split(/\r?\n/).forEach(function (l) {
      if (l[0] !== ":") return;
      var n = parseInt(l.substr(1, 2), 16), dir = parseInt(l.substr(3, 4), 16), tipo = parseInt(l.substr(7, 2), 16);
      if (tipo === 0) for (var i = 0; i < n; i++) bytes[base + dir + i] = parseInt(l.substr(9 + 2 * i, 2), 16);
      else if (tipo === 2) base = parseInt(l.substr(9, 4), 16) << 4;
      else if (tipo === 4) base = parseInt(l.substr(9, 4), 16) << 16;
    });
  }

  function crear(AVR, hex, modelos, sim, opciones) {
    opciones = opciones || {};
    var prog = new Uint16Array(0x8000 / 2);
    cargarHex(hex, new Uint8Array(prog.buffer));
    var cpu = new AVR.CPU(prog);
    new AVR.AVRTimer(cpu, AVR.timer0Config);
    new AVR.AVRTimer(cpu, AVR.timer1Config);
    new AVR.AVRTimer(cpu, AVR.timer2Config);
    var portB = new AVR.AVRIOPort(cpu, AVR.portBConfig);
    var portD = new AVR.AVRIOPort(cpu, AVR.portDConfig);
    var usart = new AVR.AVRUSART(cpu, AVR.usart0Config, F_CPU);

    var motor = opciones.modelo !== "ident";
    var p = motor ? modelos.plantas.motor : modelos.plantas.servo_velocidad;
    var ts = p.discreto.ts, cicPaso = Math.round(ts * F_CPU);
    var planta = sim.crearPlanta(modelos, p);
    var tauRC = opciones.tauRC || 5e-3, alfa = 1 - Math.exp(-ts / tauRC);

    var st = {
      alto: false, desde: 0, tiempoAlto: 0, uRC: 0, fase: 0, v: 0, a: 1, b: 0,
      objetivo: 0, entrada: [], disturbio: 0
    };
    var oyentes = { serie: null };

    portB.addListener(function () {
      var s = portB.pinState(1) === AVR.PinState.High;
      if (s === st.alto) return;
      if (st.alto) st.tiempoAlto += cpu.cycles - st.desde;
      st.desde = cpu.cycles;
      st.alto = s;
    });
    usart.onByteTransmit = function (b) { if (oyentes.serie) oyentes.serie(String.fromCharCode(b)); };

    function fijarCodificador() {
      var a, b;
      if (motor) {
        var ab = planta.canales();
        a = ab[0]; b = ab[1];
      } else {
        a = st.fase < 0.5 ? 1 : 0;
        var f = st.fase - 0.25; if (f < 0) f += 1;
        b = f < 0.5 ? 1 : 0;
      }
      if (a !== st.a) { st.a = a; portD.setPin(2, !!a); }
      if (b !== st.b) { st.b = b; portD.setPin(3, !!b); }
    }
    if (motor) { var ab0 = planta.canales(); st.a = ab0[0]; st.b = ab0[1]; }
    portD.setPin(2, !!st.a); portD.setPin(3, !!st.b);

    // Un periodo del servo: corre el AVR 480 ciclos y actualiza la planta.
    function pasoPlanta() {
      st.objetivo += cicPaso;
      while (cpu.cycles < st.objetivo) {
        AVR.avrInstruction(cpu);
        cpu.tick();
      }
      if (st.entrada.length && !usart.rxBusy) usart.writeByte(st.entrada.shift());
      var alto = st.tiempoAlto + (st.alto ? cpu.cycles - st.desde : 0);
      var cic = cicPaso + (cpu.cycles - st.objetivo);
      st.tiempoAlto = 0; st.desde = cpu.cycles;
      var d = Math.min(1, alto / cic);
      st.uRC += alfa * ((20 * d - 10) - st.uRC);
      planta.aplicar(st.uRC);
      planta.paso();
      st.v = planta.leer();
      if (!motor) {
        st.fase += 500 * st.v * ts;
        st.fase -= Math.floor(st.fase);
      }
      fijarCodificador();
    }

    return {
      cpu: cpu, portB: portB, portD: portD, usart: usart,
      ts: ts,
      // Avanza t segundos de tiempo simulado.
      correr: function (t) {
        var n = Math.round(t / ts);
        for (var i = 0; i < n; i++) pasoPlanta();
      },
      tiempo: function () { return cpu.cycles / F_CPU; },
      modelo: motor ? "motor" : "ident",
      velocidad: function () { return st.v; },
      corriente: function () { return motor ? planta.corriente() : 0; },
      entradaServo: function () { return st.uRC; },
      canales: function () { return [st.a, st.b]; },
      fijarDisturbio: function (x) { st.disturbio = x; planta.fijarDisturbio(x); },
      enviar: function (texto) {
        for (var i = 0; i < texto.length; i++) st.entrada.push(texto.charCodeAt(i));
      },
      alSerie: function (f) { oyentes.serie = f; },
      registros: function () {
        var dd = cpu.data;
        return {
          PC: cpu.pc * 2, SREG: dd[0x5f], SP: dd[0x5d] | (dd[0x5e] << 8),
          PORTB: dd[0x25], PIND: dd[0x29], DDRB: dd[0x24],
          OCR1A: dd[0x88] | (dd[0x89] << 8), UBRR0: dd[0xc4] | (dd[0xc5] << 8),
          TCCR1A: dd[0x80], TCCR1B: dd[0x81], EIMSK: dd[0x3d], ciclos: cpu.cycles
        };
      }
    };
  }

  var api = { crear: crear, cargarHex: cargarHex };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else raiz.AvrLazo = api;
})(this);
