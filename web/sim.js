// Simulación del laboratorio virtual. Repite paso a paso el algoritmo de
// src/labremoto (planta.py, motor.py, pid.py, simulacion.py) con los coeficientes que
// Python exporta en modelos.json; tests/test_web.py compara ambas salidas.
(function (raiz) {
  "use strict";

  // Coeficiente viscoso del freno en el eje del motor: la máxima velocidad con
  // el freno en x es la de la ec. (8), con el tope que ponga el límite de
  // corriente o la tensión con la entrada saturada (motor.coeficiente_freno).
  function coeficienteFreno(global, p, x) {
    if (!x) return 0;
    var q = p.parametros, esc = p.discreto.C[3];
    var v = Math.abs(global.disturbio_coef * Math.pow(x, global.disturbio_exp));
    var wm = q.n * v / esc, b = q.bm + q.bl / (q.n * q.n);
    var cI = q.kt * q.imax / wm - b;
    var cV = (q.ka * global.saturacion_entrada[1] * q.kt / wm - q.kt * q.ke) / q.r - b;
    return Math.max(0, Math.min(cI, cV));
  }

  // Motor DC con freno, carga resonante y codificador incremental (src/labremoto/motor.py,
  // PlantaMotor). opciones: {pulsos, retardo (true por defecto)}.
  function crearMotor(global, p, opciones) {
    opciones = opciones || {};
    var d = p.discreto, q = p.parametros, ts = d.ts;
    var nd = opciones.retardo === false ? 0 : d.retardo_muestras;
    var pulsos = opciones.pulsos || p.pulsos_referencia;
    var uPorWm = q.ke / q.ka, uImax = q.r * q.imax / q.ka;  // límite de corriente
    var st;
    function reiniciar() {
      st = { x: [0, 0, 0, 0], cola: new Float64Array(nd), k: 0, u: 0, ang: 0, cf: 0 };
    }
    reiniciar();
    function entrada(u) {
      if (Math.abs(u) < global.zona_muerta) u = 0;
      return Math.min(Math.max(u, global.saturacion_entrada[0]), global.saturacion_entrada[1]);
    }
    function leer() {
      var y = 0;
      for (var i = 0; i < 4; i++) y += d.C[i] * st.x[i];
      return y;
    }
    return {
      reiniciar: reiniciar,
      fijarDisturbio: function (x) { st.cf = coeficienteFreno(global, p, x); },
      fijarPulsos: function (n) { pulsos = n; },
      aplicar: function (u) { st.u = entrada(u); },
      leer: leer,
      corriente: function () { return st.x[0]; },
      angulo: function () { return st.ang; },
      canales: function () {
        var f = st.ang * pulsos / (2 * Math.PI);
        f -= Math.floor(f);
        var g = f - 0.25;
        if (g < 0) g += 1;
        return [f < 0.5 ? 1 : 0, g < 0.5 ? 1 : 0];
      },
      paso: function () {
        var ud;
        if (nd) { ud = st.cola[st.k]; st.cola[st.k] = st.u; st.k = (st.k + 1) % nd; }
        else ud = st.u;
        var x = st.x, wm = x[1];
        var umax = uPorWm * wm + uImax, umin = uPorWm * wm - uImax;
        ud = Math.min(Math.max(ud, umin), umax);
        var tf = -st.cf * wm, nuevo = new Array(4);
        for (var i = 0; i < 4; i++) {
          var acc = d.Bu[i] * ud + d.Bf[i] * tf, fila = d.A[i];
          for (var j = 0; j < 4; j++) acc += fila[j] * x[j];
          nuevo[i] = acc;
        }
        st.ang += ts * x[3];
        if (st.ang >= 2 * Math.PI) st.ang -= 2 * Math.PI;
        else if (st.ang < 0) st.ang += 2 * Math.PI;
        st.x = nuevo;
      }
    };
  }

  function crearPlanta(global, p, opciones) {
    if (p.tipo === "motor") return crearMotor(global, p, opciones);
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

  // Lazo abierto C(jw) G(jw) con el PID continuo equivalente. El motor lleva
  // además su retardo puro, salvo que retardo valga 0.
  function bode(global, nombre, g, w, retardo) {
    var c = global.plantas[nombre].continuo;
    var tau = retardo === undefined ? (c.retardo || 0) : retardo;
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
      if (tau) {
        var er = Math.cos(w[k] * tau), ei = -Math.sin(w[k] * tau), r0 = lr;
        lr = r0 * er - li * ei;
        li = r0 * ei + li * er;
      }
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

  var api = { simular: simular, bode: bode, metricas: metricas, crearPlanta: crearPlanta,
    crearMotor: crearMotor, crearPID: crearPID, coeficienteFreno: coeficienteFreno };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else raiz.LabSim = api;
})(this);
