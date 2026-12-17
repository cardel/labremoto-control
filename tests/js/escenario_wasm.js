// Corre un escenario con el WebAssembly de la pagina (web/wasm/labservo.js)
// y escribe las muestras con 17 cifras, igual que el ejecutable de PC
// firmware/src/main_escenario.cpp. Lo usa tests/test_wasm.py.
// Uso: node escenario_wasm.js kp ki kd ref modo medida ventana_us duracion cada t_dist x_dist
//        modelo pulsos retardo_motor
"use strict";
const path = require("path");
const crear = require(path.join(__dirname, "..", "..", "web", "wasm", "labservo.js"));

crear().then((M) => {
  const a = process.argv.slice(2).map(Number);
  M._lab_reiniciar();
  M._lab_fijar_ganancias(a[0], a[1], a[2]);
  M._lab_fijar_referencia(a[3]);
  M._lab_fijar_modo(a[4]);
  M._lab_fijar_medida(a[5]);
  M._lab_fijar_ventana_us(a[6]);
  M._lab_fijar_modelo(a[11]);
  M._lab_fijar_pulsos(a[12]);
  M._lab_fijar_retardo_motor(a[13]);
  const n = M._lab_simular(a[7], a[8], a[9], a[10]);
  const leer = (p) => M.HEAPF64.subarray(p / 8, p / 8 + n);
  const cols = [M._lab_t(), M._lab_r(), M._lab_y(), M._lab_u(), M._lab_v(), M._lab_i()].map(leer);
  const lineas = [];
  for (let i = 0; i < n; i++) lineas.push(cols.map((c) => c[i].toPrecision(17)).join(" "));
  process.stdout.write(lineas.join("\n") + "\n");
});
