// Simulación del laboratorio virtual. Repite paso a paso el algoritmo de
// src/labremoto (planta.py, pid.py, simulacion.py) con los coeficientes que
// Python exporta en modelos.json; tests/test_web.py compara ambas salidas.
(function (raiz) {
  "use strict";

  function crearPlanta(global, p) {
    var d = p.discreto;
    var n = d.B.length;
    var st = { x: new Array(n).fill(0), u: 0, p: 0, limV: Infinity };

    function entrada(u) {
      if (!p.no_linealidad_servo) return u;
      if (Math.abs(u) < global.zona_muerta) u = 0;
      return Math.min(Math.max(u, global.saturacion_entrada[0]), global.saturacion_entrada[1]);
    }
    function velocidad() {
      var v = d.D * st.u;
      for (var i = 0; i < n; i++) v += d.C[i] * st.x[i];
      return Math.min(Math.max(v, -st.limV), st.limV);
    }
    return {
      fijarDisturbio: function (x) {
        st.limV = x ? Math.abs(global.disturbio_coef * Math.pow(x, global.disturbio_exp)) : Infinity;
      },
      aplicar: function (u) { st.u = entrada(u); },
      leer: function () {
        var y = p.integrar ? st.p : velocidad();
        if (p.limite_salida) y = Math.min(Math.max(y, p.limite_salida[0]), p.limite_salida[1]);
        return y;
      },
      paso: function () {
        if (p.integrar) st.p += d.ts * velocidad();
        var nuevo = new Array(n);
        for (var i = 0; i < n; i++) {
          var acc = d.B[i] * st.u;
          var fila = d.A[i];
          for (var j = 0; j < n; j++) acc += fila[j] * st.x[j];
          nuevo[i] = acc;
        }
        st.x = nuevo;
      }
    };
  }

  function crearPID(g, ts, umin, umax) {
    var I = 0, D = 0, eAnt = null;
    return function (r, y) {
      var e = r - y;
      var ea = eAnt === null ? e : eAnt;
      var d = (g.tf * D + g.kd * (e - ea)) / (g.tf + ts);
      var i = I + g.ki * ts * e;
      var u = g.kp * e + i + d;
      if (u > umax) { u = umax; if (e > 0) i = I; }
      else if (u < umin) { u = umin; if (e < 0) i = I; }
      I = i; D = d; eAnt = e;
      return u;
    };
  }

  // Corre el lazo cerrado. opciones: {pid, referencia, duracion, t_escalon, disturbio: [t, x] o null}
  function simular(global, nombre, opciones) {
    var p = global.plantas[nombre];
    var ts = p.discreto.ts;
    var planta = crearPlanta(global, p);
    var pid = crearPID(opciones.pid, ts, global.rango_daq[0], global.rango_daq[1]);
    var n = Math.round(opciones.duracion / ts) + 1;
    var kDist = opciones.disturbio ? Math.round(opciones.disturbio[0] / ts) : n;
    var t = new Float64Array(n), r = new Float64Array(n), y = new Float64Array(n), u = new Float64Array(n);
    for (var k = 0; k < n; k++) {
      t[k] = k * ts;
      r[k] = t[k] >= opciones.t_escalon - ts / 2 ? opciones.referencia : 0;
      if (k === kDist) planta.fijarDisturbio(opciones.disturbio[1]);
      y[k] = planta.leer();
      u[k] = pid(r[k], y[k]);
      planta.aplicar(u[k]);
      planta.paso();
    }
    return { t: t, r: r, y: y, u: u };
  }

  // Lazo abierto C(jw) G(jw) con el PID continuo equivalente.
  function bode(global, nombre, g, w) {
    var c = global.plantas[nombre].continuo;
    function polyval(coef, re, im) {
      var a = 0, b = 0;
      for (var i = 0; i < coef.length; i++) {
        var na = a * re - b * im + coef[i];
        b = a * im + b * re;
        a = na;
      }
      return [a, b];
    }
    var mag = [], fase = [];
    for (var k = 0; k < w.length; k++) {
      var num = polyval(c.num, 0, w[k]);
      var den = polyval(c.den, 0, w[k]);
      var dd = den[0] * den[0] + den[1] * den[1];
      var gr = (num[0] * den[0] + num[1] * den[1]) / dd;
      var gi = (num[1] * den[0] - num[0] * den[1]) / dd;
      // C(jw) = kp + ki/(jw) + kd jw / (tf jw + 1)
      var q = 1 + g.tf * g.tf * w[k] * w[k];
      var cr = g.kp + g.kd * g.tf * w[k] * w[k] / q;
      var ci = -g.ki / w[k] + g.kd * w[k] / q;
      var lr = cr * gr - ci * gi;
      var li = cr * gi + ci * gr;
      mag.push(20 * Math.log10(Math.hypot(lr, li)));
      fase.push(Math.atan2(li, lr) * 180 / Math.PI);
    }
    return { mag_db: mag, fase: fase };
  }

  function metricas(t, y, final, tEscalon) {
    var kp = 0;
    for (var k = 1; k < y.length; k++) if (y[k] > y[kp]) kp = k;
    var ultimo = -1;
    for (var j = 0; j < y.length; j++) if (Math.abs(y[j] - final) > 0.02 * Math.abs(final)) ultimo = j;
    var est = ultimo < 0 ? 0 : (ultimo === y.length - 1 ? Infinity : t[ultimo + 1] - tEscalon);
    var desde = Math.floor(y.length * 0.95), s = 0;
    for (var m = desde; m < y.length; m++) s += y[m];
    return {
      sobrepaso: Math.max(0, (y[kp] - final) / Math.abs(final) * 100),
      pico: y[kp], tiempo_pico: t[kp] - tEscalon, establecimiento: est,
      error_final: final - s / (y.length - desde)
    };
  }

  var api = { simular: simular, bode: bode, metricas: metricas, crearPlanta: crearPlanta };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else raiz.LabSim = api;
})(this);
