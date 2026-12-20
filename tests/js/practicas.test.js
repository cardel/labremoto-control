// Pruebas de web/js/practicas.js. Las corre tests/test_pagina.py, o node --test sobre este archivo.
"use strict";
var test = require("node:test");
var assert = require("node:assert");
var fs = require("node:fs");
var path = require("node:path");
var P = require("../../web/js/practicas.js");

var RUTA_PRACTICAS = path.join(__dirname, "..", "..", "web", "js", "practicas.js");
var RUTA_INDEX = path.join(__dirname, "..", "..", "web", "index.html");

// Genera muestras [t, ref, y, u]: el escalón entra en tEsc y la respuesta es f(t - tEsc).
function generar(ts, duracion, tEsc, ref, f) {
  var n = Math.round(duracion / ts) + 1, m = [];
  for (var i = 0; i < n; i++) {
    var t = i * ts;
    var antes = t < tEsc - ts / 2;
    m.push([t, antes ? 0 : ref, antes ? 0 : f(t - tEsc), 0]);
  }
  return m;
}

function primerOrden(ganancia, tau) {
  return function (t) { return ganancia * (1 - Math.exp(-t / tau)); };
}

function segundoOrden(ganancia, zeta, wn) {
  var wd = wn * Math.sqrt(1 - zeta * zeta), fase = Math.acos(zeta);
  return function (t) {
    return ganancia * (1 - Math.exp(-zeta * wn * t) / Math.sqrt(1 - zeta * zeta) * Math.sin(wd * t + fase));
  };
}

test("csv: cabecera, punto decimal y salto de línea", function () {
  var s = P.csv([[0, 0, 0, 0], [0.02, 1, 0.25, 0.5]]);
  assert.strictEqual(s, "t_s,ref_V,y_V,u_V\n0,0,0,0\n0.02,1,0.25,0.5\n");
  assert.ok(s.indexOf("\r") < 0);
  assert.ok(s.indexOf(",,") < 0);
});

test("csv: recorta el ruido de coma flotante y conserva los negativos", function () {
  var s = P.csv([[0.1 + 0.2, -1, -0.5, 1e-9]]);
  assert.strictEqual(s, "t_s,ref_V,y_V,u_V\n0.3,-1,-0.5,0\n");
});

test("csv: sin muestras devuelve solo la cabecera", function () {
  assert.strictEqual(P.csv([]), "t_s,ref_V,y_V,u_V\n");
});

test("metricas: primer orden sin sobrepico", function () {
  var tau = 0.5, m = generar(0.02, 10, 1, 1, primerOrden(1, tau));
  var r = P.metricas(m);
  assert.ok(r);
  assert.ok(Math.abs(r.valorFinal - 1) < 1e-3);
  assert.ok(r.sobrepico_pct < 0.01);
  // 2 %: tau * ln(50) = 1.956 s, con un periodo de muestreo de tolerancia.
  assert.ok(Math.abs(r.establecimiento_s - tau * Math.log(50)) < 0.05, String(r.establecimiento_s));
  assert.ok(Math.abs(r.errorFinal_V) < 1e-3);
});

test("metricas: segundo orden subamortiguado con sobrepico conocido", function () {
  var zeta = 0.3, esperado = Math.exp(-Math.PI * zeta / Math.sqrt(1 - zeta * zeta)) * 100;
  var m = generar(0.005, 10, 1, 1, segundoOrden(1, zeta, 10));
  var r = P.metricas(m);
  assert.ok(r);
  assert.ok(Math.abs(r.sobrepico_pct - esperado) < 0.5, r.sobrepico_pct + " frente a " + esperado);
  assert.ok(Math.abs(r.valorFinal - 1) < 1e-3);
  // Envolvente de la oscilación: sale de la banda del 2 % antes de 1.35 s.
  assert.ok(r.establecimiento_s > 0.5 && r.establecimiento_s < 1.35, String(r.establecimiento_s));
});

test("metricas: escalón negativo en primer orden", function () {
  var tau = 0.5, m = generar(0.02, 10, 1, -2, primerOrden(-2, tau));
  var r = P.metricas(m);
  assert.ok(r);
  assert.ok(Math.abs(r.valorFinal + 2) < 1e-3);
  assert.ok(r.sobrepico_pct < 0.01);
  assert.ok(Math.abs(r.establecimiento_s - tau * Math.log(50)) < 0.05);
  assert.ok(Math.abs(r.errorFinal_V) < 1e-3);
});

test("metricas: escalón negativo en segundo orden da el mismo sobrepico", function () {
  var zeta = 0.3, esperado = Math.exp(-Math.PI * zeta / Math.sqrt(1 - zeta * zeta)) * 100;
  var r = P.metricas(generar(0.005, 10, 1, -1, segundoOrden(-1, zeta, 10)));
  assert.ok(r);
  assert.ok(Math.abs(r.sobrepico_pct - esperado) < 0.5, String(r.sobrepico_pct));
  assert.ok(r.valorFinal < 0);
});

test("metricas: usa el último cambio de la referencia", function () {
  var a = generar(0.02, 5, 1, 1, primerOrden(1, 0.2));
  var b = generar(0.02, 10, 1, 3, primerOrden(3, 0.2)).map(function (x) {
    return [x[0] + 5.02, x[1], x[2], x[3]];
  });
  var r = P.metricas(a.concat(b));
  assert.ok(r);
  assert.ok(Math.abs(r.valorFinal - 3) < 1e-2);
});

test("metricas: null con pocas muestras tras el escalón", function () {
  var m = [], i;
  for (i = 0; i < 10; i++) m.push([i * 0.02, 0, 0, 0]);
  for (i = 10; i < 29; i++) m.push([i * 0.02, 1, 1, 0]);   // 19 muestras con la nueva referencia
  assert.strictEqual(P.metricas(m), null);
  m.push([29 * 0.02, 1, 1, 0]);                             // 20 muestras
  assert.notStrictEqual(P.metricas(m), null);
});

test("metricas: null sin escalón, sin datos o con valor final casi 0", function () {
  var i, plano = [], cero = [];
  for (i = 0; i < 100; i++) plano.push([i * 0.02, 1, 1, 0]);
  assert.strictEqual(P.metricas(plano), null);
  assert.strictEqual(P.metricas([]), null);
  for (i = 0; i < 100; i++) cero.push([i * 0.02, i < 10 ? 0 : 1, 0.001, 0]);
  assert.strictEqual(P.metricas(cero), null);
});

test("metricas: si no se establece, el establecimiento es Infinity", function () {
  var m = [], i;
  for (i = 0; i < 200; i++) {
    var t = i * 0.02;
    // Oscila con amplitud del 20 % alrededor de 1 hasta la última muestra.
    m.push([t, i < 10 ? 0 : 1, i < 10 ? 0 : 1 + 0.2 * (i % 2 ? 1 : -1), 0]);
  }
  var r = P.metricas(m);
  assert.ok(r);
  assert.strictEqual(r.establecimiento_s, Infinity);
});

test("metricas: una oscilación menor que la resolución no impide el establecimiento", function () {
  var m = generar(0.02, 10, 1, 1, primerOrden(1, 0.2)).map(function (x, i) {
    return [x[0], x[1], x[0] > 5 && i % 2 ? x[2] + 0.1 : x[2], 0];
  });
  assert.ok(P.metricas(m).establecimiento_s > 8);
  assert.ok(P.metricas(m, 0.1).establecimiento_s < 1);
});

test("LISTA: entre 4 y 6 prácticas con ids únicos", function () {
  assert.ok(P.LISTA.length >= 4 && P.LISTA.length <= 6);
  var ids = P.LISTA.map(function (p) { return p.id; });
  assert.strictEqual(new Set(ids).size, ids.length);
});

test("LISTA: campos completos y ajustes dentro de los rangos de la pestaña", function () {
  var modos = ["VELOCIDAD", "POSICION", "ABIERTO"], medidas = ["TESIS", "CUAD"];
  P.LISTA.forEach(function (p) {
    ["id", "titulo", "objetivo", "comparar", "pagina"].forEach(function (c) {
      assert.ok(typeof p[c] === "string" && p[c].length > 0, p.id + "." + c);
    });
    assert.ok(Array.isArray(p.pasos) && p.pasos.length > 0, p.id + ".pasos");
    p.pasos.forEach(function (s) { assert.ok(typeof s === "string" && s.length > 0); });
    var a = p.ajustes;
    assert.ok(modos.indexOf(a.modo) >= 0, p.id + " modo");
    assert.ok(medidas.indexOf(a.medida) >= 0, p.id + " medida");
    ["kp", "ki", "kd"].forEach(function (k) {
      assert.ok(typeof a[k] === "number" && isFinite(a[k]) && a[k] >= 0, p.id + " " + k);
    });
    assert.ok(typeof a.ref === "number" && a.ref >= -6 && a.ref <= 6, p.id + " ref");
    assert.ok(Number.isInteger(a.freno) && a.freno >= 0 && a.freno <= 10, p.id + " freno");
  });
});

test("LISTA: los valores de modo y medida existen como <option> en la página", function () {
  var html = fs.readFileSync(RUTA_INDEX, "utf8");
  P.LISTA.forEach(function (p) {
    assert.ok(html.indexOf('<option value="' + p.ajustes.modo + '">') >= 0, p.id + " modo");
    assert.ok(html.indexOf('<option value="' + p.ajustes.medida + '">') >= 0, p.id + " medida");
  });
});

test("practicas.js no lleva las marcas vetadas de tests/test_textos.py", function () {
  var texto = fs.readFileSync(RUTA_PRACTICAS, "utf8").toLowerCase();
  ["\u2014", "\u00ab", "\u00bb", "prosa", "can\u00f3nic", "obligatori"].forEach(function (marca) {
    assert.ok(texto.indexOf(marca) < 0, marca);
  });
});
