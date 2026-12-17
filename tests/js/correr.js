// Uso: node correr.js <dir web>  -> imprime en JSON las corridas por defecto y el Bode.
"use strict";
const path = require("path");
const fs = require("fs");
const web = process.argv[2];
const sim = require(path.resolve(web, "sim.js"));
const global = JSON.parse(fs.readFileSync(path.join(web, "modelos.json"), "utf8"));
const salida = { corridas: {}, bode: {} };
const suma = (a) => a.reduce((s, v) => s + v, 0);
for (const [nombre, p] of Object.entries(global.plantas)) {
  const variantes = p.disturbio ? [false, true] : [false];
  const paso = Math.max(1, Math.floor(p.duracion / global.ts / 500));
  for (const con of variantes) {
    const c = sim.simular(global, nombre, {
      pid: p.pid, referencia: p.referencia, duracion: p.duracion,
      t_escalon: p.t_escalon, disturbio: con ? p.disturbio : null,
    });
    const muestra = (a) => Array.from(a).filter((_, k) => k % paso === 0);
    salida.corridas[nombre + (con ? "+disturbio" : "")] = {
      paso: paso, n: c.t.length, suma_y: suma(c.y), suma_u: suma(c.u),
      t: muestra(c.t), y: muestra(c.y), u: muestra(c.u),
      metricas: sim.metricas(c.t, c.y, p.referencia, p.t_escalon),
    };
  }
  const w = [];
  for (let k = 0; k <= 200; k++) w.push(Math.pow(10, -2 + 7 * k / 200));
  salida.bode[nombre] = Object.assign({ w: w }, sim.bode(global, nombre, p.pid, w));
}
process.stdout.write(JSON.stringify(salida));
