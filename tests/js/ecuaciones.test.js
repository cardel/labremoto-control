// Las ecuaciones de la página se leen sin error con la versión de KaTeX incluida.
"use strict";
var test = require("node:test");
var assert = require("node:assert");
var fs = require("node:fs");
var path = require("node:path");
var WEB = path.join(__dirname, "..", "..", "web");
var katex = require(path.join(WEB, "vendor", "katex", "katex.min.js"));

test("cada ecuación en LaTeX es válida", function () {
  var html = fs.readFileSync(path.join(WEB, "index.html"), "utf8");
  var hallados = html.match(/<(span|div) class="tex">[\s\S]*?<\/\1>/g) || [];
  assert.ok(hallados.length > 10);
  hallados.forEach(function (h) {
    var tex = h.replace(/<[^>]+>/g, "").replace(/&amp;/g, "&");
    assert.doesNotThrow(function () { katex.renderToString(tex, { throwOnError: true, strict: "error" }); }, tex);
  });
});

test("las fuentes que pide la hoja de estilos están incluidas", function () {
  var css = fs.readFileSync(path.join(WEB, "vendor", "katex", "katex.min.css"), "utf8");
  var rutas = css.match(/url\([^)]+\)/g) || [];
  assert.ok(rutas.length > 10);
  rutas.forEach(function (r) {
    assert.ok(fs.existsSync(path.join(WEB, "vendor", "katex", r.slice(4, -1))), r);
  });
});
