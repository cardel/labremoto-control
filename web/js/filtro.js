// Pestaña Filtro: Butterworth de cuarto orden con los componentes de la
// figura 32 (p. 41). Bode del modelo, respuesta a un seno con el modelo
// discreto de web/modelos.json y el mismo circuito en CircuitJS (Falstad).
(function (raiz) {
  "use strict";
  var G = raiz.Graficas, M = raiz.MODELOS;
  var $ = function (id) { return document.getElementById(id); };

  // Figura 32, p. 41. C11 y C21 van en la realimentación, C12 y C22 a tierra.
  // tests/test_pagina.py los compara con labremoto.modelos.COMPONENTES_FILTRO.
  var COMPONENTES = {
    R11: 5490, R12: 7500, C11: 33e-9, C12: 4.7e-9,
    R21: 13700, R22: 17800, C21: 5.6e-9, C22: 4.7e-9
  };
  var CIRCUITJS = "https://www.falstad.com/circuit/circuitjs.html";

  // Texto del circuito en el formato de CircuitJS: fuente senoidal, dos
  // Sallen-Key de ganancia unitaria y dos osciloscopios (entrada y salida).
  function circuito(f, amp) {
    var c = COMPONENTES;
    var dt = Math.min(2e-6, 1 / (f * 200));
    var vel = Math.max(1, Math.round(1 / (f * dt * 230)));
    return [
      "$ 1 " + dt + " 10.20027730826997 50 5 50 5e-11",
      "R 64 192 16 192 0 1 " + f + " " + amp + " 0 0 0.5",
      "r 64 192 160 192 0 " + c.R11,
      "r 160 192 256 192 0 " + c.R12,
      "c 256 192 256 272 0 " + c.C12 + " 0",
      "g 256 272 256 304 0",
      "w 256 192 288 192 0",
      "a 288 176 400 176 8 15 -15 1000000 0 0 100000",
      "w 288 160 288 128 0",
      "w 288 128 400 128 0",
      "w 400 128 400 176 0",
      "c 160 192 160 96 0 " + c.C11 + " 0",
      "w 160 96 416 96 0",
      "w 416 96 416 176 0",
      "w 400 176 416 176 0",
      "r 416 176 512 176 0 " + c.R21,
      "r 512 176 608 176 0 " + c.R22,
      "c 608 176 608 272 0 " + c.C22 + " 0",
      "g 608 272 608 304 0",
      "w 608 176 640 176 0",
      "a 640 160 752 160 8 15 -15 1000000 0 0 100000",
      "w 640 144 640 112 0",
      "w 640 112 752 112 0",
      "w 752 112 752 160 0",
      "c 512 176 512 64 0 " + c.C21 + " 0",
      "w 512 64 768 64 0",
      "w 768 64 768 160 0",
      "w 752 160 768 160 0",
      "O 768 160 832 160 0 0",
      "o 0 " + vel + " 0 4098 " + amp + " 0.1 0 1",
      "o 27 " + vel + " 0 4098 " + amp + " 0.1 1 1"
    ].join("\n") + "\n";
  }

  function urlCircuito(f, amp) {
    return CIRCUITJS + "?hideSidebar=true&cct=" + encodeURIComponent(circuito(f, amp));
  }

  function leer() {
    var f = Math.pow(10, Number($("f-frec").value)), amp = Number($("f-amp").value);
    f = Number(f.toPrecision(3));
    $("f-frec-v").textContent = f >= 1000 ? G.fmt(f / 1000, 2) + " kHz" : G.fmt(f, 0) + " Hz";
    $("f-amp-v").textContent = G.fmt(amp, 1) + " V";
    return { f: f, amp: amp };
  }

  // Seno a la entrada del modelo discreto (Ts = 30 us). La ganancia y la
  // fase se estiman sobre los últimos periodos completos.
  function responder(f, amp) {
    var p = M.plantas.filtro, ts = p.discreto.ts;
    var planta = raiz.LabSim.crearPlanta(M, p);
    var dur = Math.max(10 / f, 0.004) + 2 / f;
    var n = Math.round(dur / ts), t = [], u = [], y = [];
    for (var k = 0; k < n; k++) {
      var tk = k * ts, uk = amp * Math.sin(2 * Math.PI * f * tk);
      y.push(planta.leer()); u.push(uk); t.push(tk);
      planta.aplicar(uk); planta.paso();
    }
    var nUlt = Math.round(2 / f / ts), s = 0, c = 0;  // dos periodos
    for (var j = n - nUlt; j < n; j++) {
      var w = 2 * Math.PI * f * t[j];
      s += y[j] * Math.sin(w); c += y[j] * Math.cos(w);
    }
    s *= 2 / nUlt; c *= 2 / nUlt;
    return { t: t, u: u, y: y, ganancia: Math.hypot(s, c) / amp, fase: Math.atan2(c, s) * 180 / Math.PI };
  }

  function dibujar() {
    var v = leer();
    var n = 400, ex = [], w = [];
    for (var k = 0; k <= n; k++) { var e = 1 + 3.7 * k / n; ex.push(e); w.push(2 * Math.PI * Math.pow(10, e)); }
    var b = raiz.LabSim.bode(M, "filtro", { kp: 1, ki: 0, kd: 0, tf: 0 }, w);
    var mag = b.mag_db.map(function (x) { return Math.max(x, -100); }), fase = G.desenvolver(b.fase);
    var lf = Math.log10(v.f);
    var T = G.ejes(G.lienzo("f-bode-mag"), 1, 4.7, -100, 10, { log: true, etiquetaX: "frecuencia (Hz)", etiquetaY: "|H| (dB)" });
    G.trazar(T, ex, mag, "#1f6fd1");
    G.vertical(T, lf, "#c2410c");
    var TF = G.ejes(G.lienzo("f-bode-fase"), 1, 4.7, -380, 10, { log: true, etiquetaX: "frecuencia (Hz)", etiquetaY: "fase (grados)" });
    G.trazar(TF, ex, fase, "#7c3aed");
    G.vertical(TF, lf, "#c2410c");

    var r = responder(v.f, v.amp);
    var desde = Math.max(0, r.t.length - Math.round(4 / v.f / M.plantas.filtro.discreto.ts));
    var tt = r.t.slice(desde).map(function (x) { return x * 1000; });
    var TT = G.ejes(G.lienzo("f-tiempo"), tt[0], tt[tt.length - 1], -1.1 * v.amp, 1.1 * v.amp,
      { etiquetaX: "tiempo (ms)", etiquetaY: "tensión (V)" });
    G.trazar(TT, tt, r.u.slice(desde), "#6b7280");
    G.trazar(TT, tt, r.y.slice(desde), "#1f6fd1");
    G.leyenda(TT, [["entrada", "#6b7280"], ["salida del modelo", "#1f6fd1"]]);

    var hb = raiz.LabSim.bode(M, "filtro", { kp: 1, ki: 0, kd: 0, tf: 0 }, [2 * Math.PI * v.f]);
    $("f-m-bode").textContent = G.fmt(Math.pow(10, hb.mag_db[0] / 20), 3);
    $("f-m-sim").textContent = G.fmt(r.ganancia, 3);
    $("f-m-fase").textContent = G.fmt(hb.fase[0], 0) + " grados";
    $("f-m-pico").textContent = G.fmt(v.amp * Math.pow(10, hb.mag_db[0] / 20), 3) + " V";
  }

  var circuitoCargado = false;
  function sinCircuito(motivo) {
    $("f-circuitjs").style.display = "none";
    $("f-cj-aviso").textContent = motivo + " El Bode y la respuesta a un seno se calculan en el navegador.";
  }

  // Antes de poner el marco se comprueba que falstad.com responde: el evento
  // load del marco llega también cuando la carga falla.
  function cargarCircuito() {
    var v = leer(), marco = $("f-circuitjs"), url = urlCircuito(v.f, v.amp);
    circuitoCargado = true;
    $("f-cj-enlace").href = url;
    $("f-cj-aviso").textContent = "Cargando CircuitJS desde falstad.com...";
    if (typeof fetch !== "function") { sinCircuito("Este navegador no permite comprobar la conexión."); return; }
    var limite = new Promise(function (_, no) { setTimeout(function () { no(new Error("tiempo")); }, 15000); });
    Promise.race([fetch(CIRCUITJS, { mode: "no-cors", cache: "no-store" }), limite]).then(function () {
      marco.style.display = "";
      marco.src = url;
      $("f-cj-aviso").textContent = "Circuito de la figura 32 con un seno de " + $("f-frec-v").textContent +
        " y " + $("f-amp-v").textContent + " de amplitud. Abajo, los osciloscopios de entrada y salida.";
    }, function () {
      sinCircuito("CircuitJS no cargó: falstad.com no respondió.");
    });
  }

  var pendiente = false;
  function programar() {
    if (pendiente) return;
    pendiente = true;
    requestAnimationFrame(function () { pendiente = false; dibujar(); });
  }

  function iniciar() {
    $("f-frec").addEventListener("input", programar);
    $("f-amp").addEventListener("input", programar);
    $("f-cargar").addEventListener("click", cargarCircuito);
    return Promise.resolve();
  }

  function mostrar() {
    programar();
    if (!circuitoCargado) cargarCircuito();
  }

  raiz.PestanaFiltro = { iniciar: iniciar, mostrar: mostrar, circuito: circuito, COMPONENTES: COMPONENTES };
})(this);
