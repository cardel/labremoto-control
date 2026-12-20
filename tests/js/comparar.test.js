// Pruebas de web/js/comparar.js contra la simulación de web/sim.js.
"use strict";
var test = require("node:test");
var assert = require("node:assert");
var path = require("node:path");
var WEB = path.join(__dirname, "..", "..", "web");
var M = require(path.join(WEB, "modelos.json"));
var LabSim = require(path.join(WEB, "sim.js"));
var C = require(path.join(WEB, "js", "comparar.js"));

function ajustes(cambios) {
  return Object.assign({ modo: "VELOCIDAD", kp: 0.03, ki: 0.25, kd: 0, ref: 1, freno: 0, retardo: 1 }, cambios);
}
function hasta(m, t) { while (!m.avanzar(t)); return m; }

["VELOCIDAD", "POSICION"].forEach(function (modo) {
  test("avanzar por partes da lo mismo que simular de corrido: " + modo, function () {
    var m = C.crear(M, LabSim, ajustes({ modo: modo }));
    for (var t = 0.25; t <= 5; t += 0.25) hasta(m, t);
    var s = LabSim.simular(M, modo === "POSICION" ? "servo_posicion" : "servo_velocidad",
      { pid: { kp: 0.03, ki: 0.25, kd: 0, tf: 0 }, referencia: 1, duracion: 5, t_escalon: 1 });
    m.muestras.forEach(function (x) { assert.strictEqual(x[1], s.y[Math.round(x[0] / M.ts)]); });
    assert.ok(Math.abs(m.muestras.length - 251) <= 1, String(m.muestras.length));
  });
});

test("en lazo abierto el PID no actúa y la ganancia es la de la ec. (7)", function () {
  var m = hasta(C.crear(M, LabSim, ajustes({ modo: "ABIERTO", kp: 5 })), 15);
  assert.ok(Math.abs(m.valor(0.9)) < 1e-9);
  assert.ok(Math.abs(m.valor(15) - 4.85) < 0.02, String(m.valor(15)));
});

test("el freno limita la velocidad a la ec. (8)", function () {
  var m = hasta(C.crear(M, LabSim, ajustes({ modo: "ABIERTO", ref: 2, freno: 5 })), 8);
  assert.ok(Math.abs(m.valor(8) - 7.09 * Math.pow(5, -1.13)) < 0.01);
});

test("una llamada avanza poco, para no congelar la página", function () {
  var m = C.crear(M, LabSim, ajustes());
  assert.strictEqual(m.avanzar(600), false);
  assert.ok(m.muestras.length < 120);
});

test("diferencia: cuenta desde el escalón y mide RMS y máximo", function () {
  var m = hasta(C.crear(M, LabSim, ajustes()), 4), corrida = [];
  for (var t = 0; t <= 4; t += 0.02) corrida.push([t, 1, (t < 1 ? 9 : m.valor(t) + 0.1), 0]);
  var d = C.diferencia(corrida, m, 1);
  assert.ok(Math.abs(d.rms - 0.1) < 1e-9 && Math.abs(d.max - 0.1) < 1e-9);
  assert.strictEqual(C.diferencia([], m, 1), null);
});
