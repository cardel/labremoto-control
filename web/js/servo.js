// Pestaña Servo: la lógica del firmware (firmware/lib/labcore) compilada a
// WebAssembly corre contra el modelo discreto del servo identificado (ec. 7)
// o contra el motor DC con freno de src/labremoto/motor.py. Codificador,
// contador de flancos, PID, zona muerta y saturación son el mismo código C++
// que va en el ESP32.
(function (raiz) {
  "use strict";
  var G = raiz.Graficas, M = raiz.MODELOS;
  var $ = function (id) { return document.getElementById(id); };

  var RANGOS = {
    velocidad: { kp: [0, 0.3, 0.005], ki: [0, 2, 0.01], kd: [0, 0.02, 0.0005], ref: [0.2, 8, 0.1],
      planta: "servo_velocidad", modo: 1, unidad: "velocidad (V)" },
    posicion: { kp: [0, 0.6, 0.01], ki: [0, 0.2, 0.005], kd: [0, 0.1, 0.005], ref: [0.5, 20, 0.5],
      planta: "servo_posicion", modo: 2, unidad: "posición (V·s)" }
  };
  // [medida en el firmware, ventana del contador en us]
  var MEDIDAS = {
    tesis100: [0, 10000], tesis1: [0, 1000000], cuad: [1, 10000], ideal: [2, 10000]
  };

  var wasm = null, estado = { modo: "velocidad" }, pendiente = false;

  function configurar(modo, conservarFreno) {
    estado.modo = modo;
    var rg = RANGOS[modo], p = M.plantas[rg.planta];
    var inicial = { kp: p.pid.kp, ki: p.pid.ki, kd: p.pid.kd, ref: p.referencia };
    ["kp", "ki", "kd", "ref"].forEach(function (k) {
      var e = $("s-" + k);
      e.min = rg[k][0]; e.max = rg[k][1]; e.step = rg[k][2]; e.value = inicial[k];
    });
    $("s-modo").value = modo;
    if (!conservarFreno) {
      $("s-freno").checked = false;
      $("s-freno-x").value = p.disturbio[1];
      $("s-freno-t").value = p.disturbio[0];
    }
  }

  function mostrarMotor() {
    var motor = $("s-planta").value === "motor";
    $("s-bloque-motor").style.display = motor ? "" : "none";
    $("s-corriente").style.display = motor ? "" : "none";
  }

  function leer() {
    var rg = RANGOS[estado.modo], v = {};
    ["kp", "ki", "kd", "ref"].forEach(function (k) {
      v[k] = Number($("s-" + k).value);
      $("s-" + k + "-v").textContent = G.fmt(v[k], G.decimales(rg[k][2]));
    });
    v.medida = $("s-medida").value;
    v.planta = $("s-planta").value;
    v.retardo = $("s-retardo").checked;
    v.pulsos = Math.pow(2, Number($("s-pulsos").value));
    $("s-pulsos-v").textContent = String(v.pulsos);
    v.freno = $("s-freno").checked;
    v.frenoX = Number($("s-freno-x").value);
    v.frenoT = Number($("s-freno-t").value);
    $("s-freno-x-v").textContent = v.frenoX;
    $("s-freno-t-v").textContent = v.frenoT + " s";
    return v;
  }

  function simular(v) {
    var rg = RANGOS[estado.modo], p = M.plantas[rg.planta], med = MEDIDAS[v.medida];
    wasm._lab_reiniciar();
    wasm._lab_fijar_ganancias(v.kp, v.ki, v.kd);
    wasm._lab_fijar_referencia(v.ref);
    wasm._lab_fijar_modo(rg.modo);
    wasm._lab_fijar_medida(med[0]);
    wasm._lab_fijar_ventana_us(med[1]);
    wasm._lab_fijar_modelo(v.planta === "motor" ? 1 : 0);
    wasm._lab_fijar_pulsos(v.pulsos);
    wasm._lab_fijar_retardo_motor(v.retardo ? 1 : 0);
    var cada = 33;  // una muestra por milisegundo
    var n = wasm._lab_simular(p.duracion, cada, v.frenoT, v.freno ? v.frenoX : 0);
    function arr(ptr) { return Array.prototype.slice.call(wasm.HEAPF64.subarray(ptr / 8, ptr / 8 + n)); }
    return { t: arr(wasm._lab_t()), r: arr(wasm._lab_r()), y: arr(wasm._lab_y()), u: arr(wasm._lab_u()),
      v: arr(wasm._lab_v()), i: arr(wasm._lab_i()), errores: wasm._lab_errores_cuadratura() };
  }

  function dibujar() {
    if (!wasm) return;
    var v = leer(), rg = RANGOS[estado.modo];
    var t0 = performance.now();
    var c = simular(v);
    var dt = performance.now() - t0;
    var paso = Math.max(1, Math.floor(c.t.length / 1500));

    var series = [c.y, c.r];
    if (estado.modo === "velocidad" && v.medida !== "ideal") series.push(c.v);
    var ry = G.rango(series, [0]);
    var T = G.ejes(G.lienzo("s-tiempo"), 0, c.t[c.t.length - 1], ry[0], ry[1],
      { etiquetaX: "tiempo (s)", etiquetaY: rg.unidad });
    G.trazar(T, c.t, c.r, "#6b7280", { paso: paso });
    var items = [["referencia", "#6b7280"], ["medida por el firmware", "#1f6fd1"]];
    if (estado.modo === "velocidad" && v.medida !== "ideal") {
      G.trazar(T, c.t, c.v, "#16a34a", { paso: paso, ancho: 1.2, guiones: [5, 3] });
      items.push(["velocidad del modelo", "#16a34a"]);
    }
    G.trazar(T, c.t, c.y, "#1f6fd1", { paso: paso });
    if (v.freno) { G.vertical(T, v.frenoT, "#c2410c"); items.push(["entra el freno", "#c2410c"]); }
    G.leyenda(T, items);

    var ru = G.rango([c.u]);
    var TA = G.ejes(G.lienzo("s-accion"), 0, c.t[c.t.length - 1], ru[0], ru[1],
      { etiquetaX: "tiempo (s)", etiquetaY: "acción de control u (V)" });
    G.trazar(TA, c.t, c.u, "#c2410c", { paso: paso });
    var imax = 0;
    if (v.planta === "motor") {
      var ri = G.rango([c.i], [0]);
      var TI = G.ejes(G.lienzo("s-corriente"), 0, c.t[c.t.length - 1], ri[0], ri[1],
        { etiquetaX: "tiempo (s)", etiquetaY: "corriente de armadura (A)" });
      G.trazar(TI, c.t, c.i, "#7c3aed", { paso: paso });
      if (v.freno) G.vertical(TI, v.frenoT, "#c2410c");
      c.i.forEach(function (x) { imax = Math.max(imax, Math.abs(x)); });
    }
    $("s-m-imax").textContent = v.planta === "motor" ? G.fmt(imax, 2) + " A" : "no aplica";

    // En velocidad las métricas van sobre la velocidad del modelo: la medida
    // del contador salta de 0.2 en 0.2 V y daría un sobrepaso de una cuenta.
    var base = estado.modo === "velocidad" ? c.v : c.y;
    $("s-m-base").textContent = estado.modo === "velocidad" ? "Métricas sobre la velocidad del modelo"
      : "Métricas sobre la posición que integra el firmware";
    var met = raiz.LabSim.metricas(c.t, base, v.ref, 0);
    $("s-m-sobrepaso").textContent = G.fmt(met.sobrepaso, 1) + " %";
    $("s-m-pico").textContent = G.fmt(met.tiempo_pico, 2) + " s";
    $("s-m-est").textContent = isFinite(met.establecimiento) ? G.fmt(met.establecimiento, 2) + " s" : "no se establece";
    $("s-m-error").textContent = G.fmt(met.error_final, 3);
    $("s-m-pasos").textContent = Math.round(M.plantas[rg.planta].duracion / M.ts).toLocaleString("es-CO");
    $("s-m-ms").textContent = G.fmt(dt, 0) + " ms";
    $("s-m-cuad").textContent = v.medida === "cuad" ? String(c.errores) : "no aplica";
    dibujarBode(rg.planta, v);
  }

  // El motor no tiene modelo continuo de posición: se le suma el integrador
  // por software (-20 dB por década y -90 grados).
  function dibujarBode(planta, v) {
    var n = 300, f = [], w = [];
    for (var k = 0; k <= n; k++) { var e = -2 + 4 * k / n; f.push(e); w.push(2 * Math.PI * Math.pow(10, e)); }
    var motor = v.planta === "motor";
    var b = raiz.LabSim.bode(M, motor ? "motor" : planta, { kp: v.kp, ki: v.ki, kd: v.kd, tf: 0 }, w,
      motor && !v.retardo ? 0 : undefined);
    if (motor && estado.modo === "posicion") {
      b.mag_db = b.mag_db.map(function (x, i) { return x - 20 * Math.log10(w[i]); });
      b.fase = b.fase.map(function (x) { return x - 90; });
    }
    var mag = b.mag_db.map(function (x) { return isFinite(x) ? Math.max(x, -120) : -120; });
    var fase = G.desenvolver(b.fase);
    var lm = G.rango([mag], [0]);
    var T = G.ejes(G.lienzo("s-bode-mag"), -2, 2, lm[0], lm[1], { log: true, etiquetaX: "frecuencia (Hz)", etiquetaY: "magnitud (dB)" });
    G.trazar(T, f, mag.map(function () { return 0; }), "#9aa3b2", { ancho: 1 });
    G.trazar(T, f, mag, "#1f6fd1");
    var lf = G.rango([fase]);
    var TF = G.ejes(G.lienzo("s-bode-fase"), -2, 2, lf[0], lf[1], { log: true, etiquetaX: "frecuencia (Hz)", etiquetaY: "fase (grados)" });
    G.trazar(TF, f, fase, "#7c3aed");
    var cruce = -1;
    for (var i = 1; i < mag.length; i++) if (mag[i - 1] >= 0 && mag[i] < 0) cruce = i;
    if (cruce < 0) { $("s-m-mf").textContent = "sin cruce"; return; }
    var mf = ((fase[cruce] + 180) % 360 + 540) % 360 - 180;
    $("s-m-mf").textContent = G.fmt(mf, 1) + " grados en " + G.fmt(Math.pow(10, f[cruce]), 2) + " Hz";
  }

  function programar() {
    if (pendiente) return;
    pendiente = true;
    requestAnimationFrame(function () { pendiente = false; dibujar(); });
  }

  function iniciar(opciones) {
    configurar(opciones && opciones.modo === "posicion" ? "posicion" : "velocidad");
    if (opciones && opciones.freno) $("s-freno").checked = true;
    if (opciones && opciones.motor) $("s-planta").value = "motor";
    $("s-retardo-ms").textContent = G.fmt(M.plantas.motor.parametros.retardo * 1000, 0);
    mostrarMotor();
    ["s-kp", "s-ki", "s-kd", "s-ref", "s-freno-x", "s-freno-t", "s-pulsos"].forEach(function (id) { $(id).addEventListener("input", programar); });
    ["s-medida", "s-freno", "s-retardo"].forEach(function (id) { $(id).addEventListener("change", programar); });
    $("s-planta").addEventListener("change", function () { mostrarMotor(); programar(); });
    $("s-modo").addEventListener("change", function () { configurar(this.value); programar(); });
    $("s-restaurar").addEventListener("click", function () { configurar(estado.modo); programar(); });
    return raiz.crearLabServo().then(function (m) { wasm = m; $("s-estado").textContent = ""; });
  }

  raiz.PestanaServo = { iniciar: iniciar, mostrar: programar };
})(this);
