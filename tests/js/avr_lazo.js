// Corre en node el Arduino Uno simulado (web/vendor/avr8js.min.js) con el
// firmware web/firmware/uno.hex y el servo de web/js/avr_lazo.js, y escribe
// en JSON las lineas del monitor serie y la velocidad del modelo.
// Uso: node avr_lazo.js [segundos] [orden serie o "-"] [motor | ident]
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const web = path.join(__dirname, "..", "..", "web");
vm.runInThisContext(fs.readFileSync(path.join(web, "vendor", "avr8js.min.js"), "utf8"));
const AVR = globalThis.AVR8js || AVR8js; // eslint-disable-line no-undef
const AvrLazo = require(path.join(web, "js", "avr_lazo.js"));
const LabSim = require(path.join(web, "sim.js"));
const modelos = JSON.parse(fs.readFileSync(path.join(web, "modelos.json"), "utf8"));
const hex = fs.readFileSync(path.join(web, "firmware", "uno.hex"), "utf8");

const segundos = Number(process.argv[2] || 6);
const orden = process.argv[3] && process.argv[3] !== "-" ? process.argv[3] : null;
const s = AvrLazo.crear(AVR, hex, modelos, LabSim, { modelo: process.argv[4] || "motor" });
let texto = "";
s.alSerie((c) => { texto += c; });
const vel = [];
const t0 = Date.now();
for (let k = 0; k < segundos * 100; k++) {
  if (orden && k === 100) s.enviar(orden + "\n");
  s.correr(0.01);
  vel.push([s.tiempo(), s.velocidad(), s.entradaServo(), s.corriente()]);
}
const reloj = (Date.now() - t0) / 1000;
process.stdout.write(JSON.stringify({
  lineas: texto.split("\n"), velocidad: vel, modelo: s.modelo, reloj_s: reloj, simulado_s: s.tiempo(),
  registros: s.registros()
}));
