// Pestaña Microcontrolador: Arduino Uno simulado con AVR8js corriendo el
// firmware compilado de firmware/src/main_uno.cpp (pio run -e uno). La
// planta simulada en JavaScript (web/js/avr_lazo.js), el motor con freno o
// el modelo identificado, lee el PWM del pin 9 y devuelve los pulsos del
// codificador por los pines 2 y 3.
(function (raiz) {
  "use strict";
  var G = raiz.Graficas, M = raiz.MODELOS;
  var $ = function (id) { return document.getElementById(id); };

  var sim = null, visible = false, pausado = false;
  var linea = "", lineas = [], muestras = [], modelo = [];
  var ancla = null, ultimoModelo = 0, medidor = { real: 0, sim: 0, factor: 0 };
  var VENTANA = 10;  // segundos en la gráfica

  function hex(v, n) { return "0x" + v.toString(16).toUpperCase().padStart(n, "0"); }

  function reiniciar() {
    sim = raiz.AvrLazo.crear(raiz.AVR8js, raiz.FIRMWARE_UNO, M, raiz.LabSim, { modelo: $("m-modelo").value });
    linea = ""; lineas = []; muestras = []; modelo = []; ultimoModelo = 0; ancla = null;
    sim.alSerie(function (ch) {
      if (ch === "\r") return;
      if (ch !== "\n") { linea += ch; return; }
      lineas.push(linea);
      if (lineas.length > 300) lineas.shift();
      var p = linea.split(" ");
      if (p[0] === "M" && p.length === 5) {
        muestras.push([Number(p[1]) / 1000, Number(p[2]), Number(p[3]), Number(p[4])]);
        if (muestras.length > 4000) muestras.shift();
      }
      linea = "";
      $("m-serie").textContent = lineas.slice(-14).join("\n");
    });
    $("m-freno").value = 0;
    $("m-freno-v").textContent = "sin freno";
  }

  function avanzar(ahora) {
    if (!ancla) ancla = { real: ahora, sim: sim.tiempo() };
    var meta = ancla.sim + (ahora - ancla.real) / 1000;
    // Si el navegador no alcanza el tiempo real, se reancla y se sigue más lento.
    if (meta - sim.tiempo() > 0.25) { ancla = { real: ahora, sim: sim.tiempo() }; meta = sim.tiempo() + 0.05; }
    var limite = performance.now() + 20, n = 0;
    while (sim.tiempo() < meta && n < 40 && performance.now() < limite) {
      sim.correr(0.002);
      n++;
      if (sim.tiempo() - ultimoModelo >= 0.01) {
        ultimoModelo = sim.tiempo();
        modelo.push([sim.tiempo(), sim.velocidad(), sim.entradaServo()]);
        if (modelo.length > 4000) modelo.shift();
      }
    }
  }

  function dibujar() {
    var t1 = sim.tiempo(), t0 = Math.max(0, t1 - VENTANA);
    var ms = muestras.filter(function (m) { return m[0] >= t0; });
    var mv = modelo.filter(function (m) { return m[0] >= t0; });
    var col = function (a, i) { return a.map(function (x) { return x[i]; }); };
    var ry = G.rango([col(ms, 2), col(mv, 1)], [0, 1]);
    var T = G.ejes(G.lienzo("m-tiempo"), t0, Math.max(t1, t0 + 1), ry[0], ry[1],
      { etiquetaX: "tiempo simulado (s)", etiquetaY: "velocidad (V)" });
    if (ms.length > 1) G.trazar(T, col(ms, 0), col(ms, 1), "#6b7280");
    if (mv.length > 1) G.trazar(T, col(mv, 0), col(mv, 1), "#16a34a", { ancho: 1.2, guiones: [5, 3] });
    if (ms.length > 1) G.trazar(T, col(ms, 0), col(ms, 2), "#1f6fd1");
    G.leyenda(T, [["referencia", "#6b7280"], ["medida por el Uno (serie)", "#1f6fd1"], ["velocidad del modelo", "#16a34a"]]);
    var ru = G.rango([col(ms, 3), col(mv, 2)], [0]);
    var TA = G.ejes(G.lienzo("m-accion"), t0, Math.max(t1, t0 + 1), ru[0], ru[1],
      { etiquetaX: "tiempo simulado (s)", etiquetaY: "u (V)" });
    if (ms.length > 1) G.trazar(TA, col(ms, 0), col(ms, 3), "#c2410c");
    if (mv.length > 1) G.trazar(TA, col(mv, 0), col(mv, 2), "#7c3aed", { ancho: 1.2, guiones: [5, 3] });
    G.leyenda(TA, [["u calculada por el Uno", "#c2410c"], ["u tras el filtro RC", "#7c3aed"]]);
  }

  function registros(ahora) {
    var r = sim.registros(), ab = sim.canales();
    $("m-reg").innerHTML = [
      ["PC", hex(r.PC, 4)], ["SREG", hex(r.SREG, 2)], ["SP", hex(r.SP, 4)],
      ["DDRB", hex(r.DDRB, 2)], ["PORTB", hex(r.PORTB, 2)], ["PIND", hex(r.PIND, 2)],
      ["TCCR1A", hex(r.TCCR1A, 2)], ["TCCR1B", hex(r.TCCR1B, 2)], ["EIMSK", hex(r.EIMSK, 2)],
      ["OCR1A", r.OCR1A + " de 1023"], ["UBRR0", String(r.UBRR0)], ["ciclos", r.ciclos.toLocaleString("es-CO")]
    ].map(function (x) { return "<div>" + x[0] + "<b>" + x[1] + "</b></div>"; }).join("");
    var d = r.OCR1A / 1023;
    $("m-pwm").textContent = G.fmt(d * 100, 1) + " % (u = " + G.fmt(20 * d - 10, 2) + " V)";
    $("m-led-a").value = !!ab[0];
    $("m-led-b").value = !!ab[1];
    $("m-led-pwm").brightness = d;
    $("m-led-pwm").value = d > 0.01;
    $("m-tsim").textContent = G.fmt(sim.tiempo(), 2) + " s";
    $("m-corriente").textContent = sim.modelo === "motor" ? G.fmt(sim.corriente(), 2) + " A" : "no aplica";
    if (ahora - medidor.real > 1000) {
      if (medidor.real) medidor.factor = (sim.tiempo() - medidor.sim) / ((ahora - medidor.real) / 1000);
      medidor.real = ahora; medidor.sim = sim.tiempo();
    }
    $("m-factor").textContent = pausado ? "en pausa" : G.fmt(medidor.factor, 2) + " veces el tiempo real";
  }

  var cuadros = 0;
  function cuadro(ahora) {
    if (!visible) return;
    if (!pausado) avanzar(ahora);
    registros(ahora);
    if (cuadros++ % 3 === 0) dibujar();
    requestAnimationFrame(cuadro);
  }

  function enviar(texto) {
    if (!texto) return;
    sim.enviar(texto + "\n");
    lineas.push("> " + texto);
    $("m-serie").textContent = lineas.slice(-14).join("\n");
  }

  function iniciar() {
    if (!raiz.AVR8js || !raiz.FIRMWARE_UNO) {
      $("m-estado").textContent = "Falta web/vendor/avr8js.min.js o web/firmware/uno_hex.js.";
      return Promise.resolve();
    }
    reiniciar();
    $("m-enviar").addEventListener("click", function () { enviar($("m-orden").value.trim()); $("m-orden").value = ""; });
    $("m-orden").addEventListener("keydown", function (e) { if (e.key === "Enter") $("m-enviar").click(); });
    Array.prototype.forEach.call(document.querySelectorAll("[data-orden]"), function (b) {
      b.addEventListener("click", function () { enviar(b.getAttribute("data-orden")); });
    });
    $("m-pausa").addEventListener("click", function () {
      pausado = !pausado; ancla = null;
      this.textContent = pausado ? "Seguir" : "Pausar";
    });
    $("m-reiniciar").addEventListener("click", function () { reiniciar(); });
    $("m-modelo").addEventListener("change", function () { reiniciar(); });
    $("m-freno").addEventListener("input", function () {
      var x = Number(this.value);
      sim.fijarDisturbio(x);
      $("m-freno-v").textContent = x ? String(x) : "sin freno";
    });
    $("m-estado").textContent = "";
    return Promise.resolve();
  }

  function mostrar() {
    if (!sim) return;
    if (!visible) { visible = true; ancla = null; requestAnimationFrame(cuadro); }
  }
  function ocultar() { visible = false; }

  raiz.PestanaMicro = { iniciar: iniciar, mostrar: mostrar, ocultar: ocultar };
})(this);
