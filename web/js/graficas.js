// Utilidades de dibujo en canvas compartidas por las tres pestañas.
(function (raiz) {
  "use strict";

  function decimales(paso) { var s = String(paso); return s.indexOf(".") < 0 ? 0 : s.length - s.indexOf(".") - 1; }
  function fmt(v, d) { var s = Number(v).toFixed(d); return /^-0\.?0*$/.test(s) ? s.slice(1) : s; }

  function marcasLineales(a, b, n) {
    var paso = Math.pow(10, Math.floor(Math.log10((b - a) / n)));
    var err = (b - a) / n / paso;
    paso *= err >= 5 ? 5 : err >= 2 ? 2 : 1;
    var r = [];
    for (var x = Math.ceil(a / paso) * paso; x <= b + paso * 1e-9; x += paso) r.push(+x.toFixed(12));
    return r;
  }

  function etiquetaLog(e) {
    var v = Math.pow(10, e);
    return v >= 1000 ? (v / 1000) + " k" : String(+v.toPrecision(3));
  }

  // Devuelve {ctx, w, h} con el canvas ajustado al ancho visible.
  function lienzo(c) {
    if (typeof c === "string") c = document.getElementById(c);
    var dpr = window.devicePixelRatio || 1;
    var w = c.clientWidth || 600, h = Number(c.getAttribute("height"));
    c.width = w * dpr; c.height = h * dpr; c.style.height = h + "px";
    var ctx = c.getContext("2d"); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { ctx: ctx, w: w, h: h };
  }

  var MARGEN = { l: 52, r: 22, t: 18, b: 34 };

  function ejes(L, xmin, xmax, ymin, ymax, op) {
    var ctx = L.ctx, w = L.w, h = L.h, m = MARGEN;
    op = op || {};
    ctx.clearRect(0, 0, w, h);
    ctx.font = "11px system-ui, sans-serif";
    ctx.strokeStyle = "#e3e6eb"; ctx.fillStyle = "#5b6475"; ctx.lineWidth = 1;
    var X = function (x) { return m.l + (x - xmin) / (xmax - xmin) * (w - m.l - m.r); };
    var Y = function (y) { return h - m.b - (y - ymin) / (ymax - ymin) * (h - m.t - m.b); };
    var marcas = [];
    if (op.log) for (var e = Math.ceil(xmin); e <= xmax; e++) marcas.push(e);
    else marcas = marcasLineales(xmin, xmax, 8);
    marcas.forEach(function (x) {
      ctx.beginPath(); ctx.moveTo(X(x), m.t); ctx.lineTo(X(x), h - m.b); ctx.stroke();
      var txt = op.log ? etiquetaLog(x) : String(+x.toPrecision(3));
      ctx.fillText(txt, X(x) - ctx.measureText(txt).width / 2, h - m.b + 13);
    });
    marcasLineales(ymin, ymax, Math.max(2, Math.floor((h - m.t - m.b) / 32))).forEach(function (y) {
      ctx.beginPath(); ctx.moveTo(m.l, Y(y)); ctx.lineTo(w - m.r, Y(y)); ctx.stroke();
      var txt = String(+y.toPrecision(3));
      ctx.fillText(txt, m.l - 6 - ctx.measureText(txt).width, Y(y) + 4);
    });
    ctx.strokeStyle = "#9aa3b2"; ctx.strokeRect(m.l, m.t, w - m.l - m.r, h - m.t - m.b);
    if (op.etiquetaX) ctx.fillText(op.etiquetaX, w - m.r - ctx.measureText(op.etiquetaX).width, h - 3);
    if (op.etiquetaY) ctx.fillText(op.etiquetaY, m.l + 4, m.t - 5);
    return { X: X, Y: Y, ctx: ctx, L: L };
  }

  function trazar(T, xs, ys, color, op) {
    op = op || {};
    var ctx = T.ctx, paso = op.paso || 1;
    ctx.save();
    ctx.strokeStyle = color; ctx.lineWidth = op.ancho || 1.6;
    if (op.guiones) ctx.setLineDash(op.guiones);
    ctx.beginPath();
    for (var k = 0; k < xs.length; k += paso) {
      if (k === 0) ctx.moveTo(T.X(xs[k]), T.Y(ys[k])); else ctx.lineTo(T.X(xs[k]), T.Y(ys[k]));
    }
    ctx.stroke();
    ctx.restore();
  }

  function vertical(T, x, color) {
    var ctx = T.ctx, m = MARGEN;
    ctx.save(); ctx.strokeStyle = color; ctx.setLineDash([4, 4]); ctx.beginPath();
    ctx.moveTo(T.X(x), m.t); ctx.lineTo(T.X(x), T.L.h - m.b); ctx.stroke(); ctx.restore();
  }

  function rango(arrs, extra) {
    var lo = Infinity, hi = -Infinity;
    arrs.forEach(function (arr) {
      for (var k = 0; k < arr.length; k++) { if (arr[k] < lo) lo = arr[k]; if (arr[k] > hi) hi = arr[k]; }
    });
    (extra || []).forEach(function (v) { lo = Math.min(lo, v); hi = Math.max(hi, v); });
    if (!isFinite(lo)) { lo = -1; hi = 1; }
    var pad = (hi - lo) * 0.08 || 0.5;
    return [lo - pad, hi + pad];
  }

  function leyenda(T, items) {
    var ctx = T.ctx, x = T.L.w - MARGEN.r - 190, y = MARGEN.t + 14;
    ctx.fillStyle = "rgba(255, 255, 255, 0.88)";
    ctx.fillRect(x - 6, y - 14, 186, items.length * 15 + 6);
    items.forEach(function (it, i) {
      ctx.fillStyle = it[1]; ctx.fillRect(x, y + i * 15 - 8, 14, 3);
      ctx.fillStyle = "#1d2330"; ctx.fillText(it[0], x + 20, y + i * 15 - 3);
    });
  }

  // Desenvuelve la fase para que no salte 360 grados.
  function desenvolver(fase) {
    var f = fase.slice();
    for (var j = 1; j < f.length; j++) {
      while (f[j] - f[j - 1] > 180) f[j] -= 360;
      while (f[j] - f[j - 1] < -180) f[j] += 360;
    }
    return f;
  }

  raiz.Graficas = {
    decimales: decimales, fmt: fmt, lienzo: lienzo, ejes: ejes, trazar: trazar, vertical: vertical,
    rango: rango, leyenda: leyenda, desenvolver: desenvolver
  };
})(this);
