// Comparación de la pestaña Motor con freno remoto: el modelo que identificó la tesis,
// la ec. (7), con el mismo experimento que recibe el banco. Avanza al ritmo de las
// muestras que llegan, en el navegador y sin red. No tiene codificador ni contador: es el
// laboratorio simulado de la tesis frente al banco, que es el emulado (p. 82 y 83).
// Módulo sin DOM: corre en el navegador (window.Comparar) y en Node (require).
(function (raiz) {
  "use strict";

  var MUESTRA_S = 0.02;      // la misma del banco
  var ADELANTO_MAX_S = 2;    // lo que avanza como máximo en una llamada, para no congelar la página

  // ajustes: {modo: "VELOCIDAD", "POSICION" o "ABIERTO", kp, ki, kd, ref, freno, retardo}
  function crear(global, LabSim, ajustes) {
    var p = global.plantas[ajustes.modo === "POSICION" ? "servo_posicion" : "servo_velocidad"];
    var ts = p.discreto.ts, planta = LabSim.crearPlanta(global, p);
    var pid = LabSim.crearPID({ kp: ajustes.kp, ki: ajustes.ki, kd: ajustes.kd, tf: 0 }, ts,
      global.rango_daq[0], global.rango_daq[1]);
    var k = 0, muestras = [];
    planta.fijarDisturbio(ajustes.freno);

    // Avanza hasta el tiempo del banco t. Devuelve true si ya lo alcanzó.
    function avanzar(t) {
      var meta = Math.min(t, k * ts + ADELANTO_MAX_S);
      while (k * ts <= meta + ts / 2) {
        var ahora = k * ts, r = ahora >= ajustes.retardo - ts / 2 ? ajustes.ref : 0, y = planta.leer();
        if (ahora >= muestras.length * MUESTRA_S - ts / 2) muestras.push([ahora, y]);
        planta.aplicar(ajustes.modo === "ABIERTO" ? r : pid(r, y));
        planta.paso();
        k++;
      }
      return meta === t;
    }

    function valor(t) {
      var x = t / MUESTRA_S, i = Math.floor(x + 1e-9);
      if (i < 0 || i >= muestras.length) return null;
      if (i + 1 >= muestras.length) return muestras[i][1];
      return muestras[i][1] + (muestras[i + 1][1] - muestras[i][1]) * (x - i);
    }

    return { modo: ajustes.modo, avanzar: avanzar, valor: valor, muestras: muestras };
  }

  // Diferencia entre el banco y el modelo desde el escalón: {rms, max} en la unidad de la
  // salida, o null si no hay datos. corrida: arreglos [t_s, ref, y, u].
  function diferencia(corrida, modelo, desde) {
    var n = 0, suma = 0, max = 0;
    corrida.forEach(function (m) {
      var v = m[0] >= desde ? modelo.valor(m[0]) : null;
      if (v === null) return;
      var e = Math.abs(m[2] - v);
      n++; suma += e * e; max = Math.max(max, e);
    });
    return n ? { rms: Math.sqrt(suma / n), max: max } : null;
  }

  var api = { crear: crear, diferencia: diferencia };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else raiz.Comparar = api;
})(this);
