// Pestaña Motor con freno remoto: el experimento de la pestaña Servo contra el
// banco virtual (scripts/banco_virtual.py), que corre en un servidor y se
// conecta a un broker MQTT (EMQX Serverless en el diseño de 2026).
// La página no corre el lazo: publica órdenes del protocolo del firmware y
// grafica las líneas M que devuelve el banco. Las reglas del banco (turnos,
// órdenes aceptadas, límites) están en src/labremoto/remoto.py.
//
// Para respetar los límites del broker la página manda como mucho 4 mensajes
// por segundo, junta varias órdenes en un mensaje, no se reconecta sola y no
// guarda la contraseña: el estudiante la escribe cada vez.
(function (raiz) {
  "use strict";
  var G = raiz.Graficas;
  var $ = function (id) { return document.getElementById(id); };
  var CONFIG = raiz.REMOTO_CONFIG || {};

  var ESPACIO_MS = 250;        // un mensaje cada 250 ms como máximo
  var LINEAS_POR_MENSAJE = 8;  // el banco descarta las que pasen de 8
  var COLA_MAX = 24;
  var LATIDO_MS = 20000;       // el banco suelta el turno tras 60 s sin órdenes
  var ESTADOS = { en_linea: "en línea", sin_cuota: "sin cuota este mes", desconectado: "apagado" };
  var VENTANA = 10;            // segundos en la gráfica

  var cliente = null, cid = "", temas = null, visible = false;
  var cola = [], muestras = [], lineas = [];
  var turno = { mio: false, ocupado: false, restante: 0, desde: 0 };
  var cerrado = true, estadoBanco = "sin datos", ultimoLatido = 0, ultimoDibujo = 0;

  // FNV-1a de 32 bits, la misma de remoto.huella() en Python.
  function huella(s) {
    var h = 0x811c9dc5;
    for (var i = 0; i < s.length; i++) {
      h ^= s.charCodeAt(i) & 0xff;
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    return ("0000000" + h.toString(16)).slice(-8);
  }

  function idAleatorio() {
    var b = new Uint8Array(8);
    (raiz.crypto || window.crypto).getRandomValues(b);
    return "web-" + Array.prototype.map.call(b, function (x) { return ("0" + x.toString(16)).slice(-2); }).join("");
  }

  function registrar(texto) {
    lineas.push(texto);
    if (lineas.length > 200) lineas.shift();
    $("r-serie").textContent = lineas.slice(-14).join("\n");
  }

  function conectando() { return !!(cliente && !cliente.connected && !cerrado); }
  function conectado() { return !!(cliente && cliente.connected); }

  function enviar(orden) {
    if (!conectado()) { registrar("(sin conexión) " + orden); return; }
    if (cola.length >= COLA_MAX) { registrar("(cola llena, se descarta) " + orden); return; }
    cola.push(orden);
  }

  // Saca de la cola hasta 8 órdenes y las publica en un solo mensaje.
  function bombear() {
    if (!conectado() || !cola.length) return;
    var lote = cola.splice(0, LINEAS_POR_MENSAJE);
    cliente.publish(temas.orden, lote.join("\n"), { qos: 0 });
    lote.forEach(function (o) { registrar("> " + o); });
  }

  function alMensaje(tema, carga) {
    var texto = carga.toString();
    if (tema === temas.turno) {
      var p = texto.split(" ");
      turno.ocupado = p[0] === "TURNO";
      turno.mio = turno.ocupado && p[1] === huella(cid);
      turno.restante = turno.ocupado ? Number(p[2]) || 0 : 0;
      turno.desde = performance.now();
    } else if (tema === temas.estado) {
      estadoBanco = texto;
    } else if (tema === temas.salida) {
      texto.split("\n").forEach(function (l) {
        var p = l.split(" ");
        if (p[0] === "M" && p.length === 5) {
          var m = [Number(p[1]) / 1000, Number(p[2]), Number(p[3]), Number(p[4])];
          // INICIO reinicia el tiempo del banco: se empieza una gráfica nueva.
          if (muestras.length && m[0] < muestras[muestras.length - 1][0]) muestras = [];
          muestras.push(m);
          if (muestras.length > 3000) muestras.shift();
        } else if (l) {
          registrar(l);
        }
      });
    }
    actualizar();
  }

  function conectar() {
    if (conectando()) return;
    if (!raiz.mqtt) { registrar("Falta web/vendor/mqtt.min.js."); return; }
    var url = $("r-url").value.trim(), banco = $("r-banco").value.trim() || "banco1";
    if (url.indexOf("wss://") !== 0) { registrar("La dirección del broker empieza por wss://"); return; }
    try { localStorage.setItem("remoto.url", url); localStorage.setItem("remoto.banco", banco); } catch (e) { /* sin almacenamiento */ }
    cid = idAleatorio();
    var base = "lab/" + banco;
    temas = { orden: base + "/orden/" + cid, salida: base + "/salida/" + cid,
              turno: base + "/turno", estado: base + "/estado" };
    estadoBanco = "sin datos";
    cerrado = false;
    cliente = raiz.mqtt.connect(url, {
      clientId: cid, username: $("r-usuario").value.trim(), password: $("r-clave").value,
      clean: true, keepalive: 60, connectTimeout: 10000, reconnectPeriod: 0, protocolVersion: 4
    });
    $("r-clave").value = "";
    registrar("Conectando como " + cid + "...");
    cliente.on("connect", function () {
      cliente.subscribe([temas.salida, temas.turno, temas.estado], { qos: 0 });
      registrar("Conectado.");
      actualizar();
    });
    cliente.on("message", alMensaje);
    cliente.on("error", function (e) { registrar("Error: " + (e && e.message ? e.message : e)); });
    cliente.on("close", function () {
      registrar("Desconectado.");
      cerrado = true;
      cola = []; turno = { mio: false, ocupado: false, restante: 0, desde: 0 };
      actualizar();
    });
    actualizar();
  }

  function desconectar() {
    if (!cliente) return;
    if (turno.mio && conectado()) cliente.publish(temas.orden, "PARO\nSOLTAR", { qos: 0 });
    cliente.end(false);
  }

  function ordenesDelExperimento() {
    var n = function (id) { return Number($(id).value); };
    return [
      "MODO " + $("r-modo").value,
      "MEDIDA " + $("r-medida").value,
      "PID " + n("r-kp") + " " + n("r-ki") + " " + n("r-kd"),
      "MUESTRA 20",
      "RETARDO 1",
      "REF " + n("r-ref"),
      "DIST " + n("r-freno")
    ];
  }

  function restante() {
    return Math.max(0, turno.restante - (performance.now() - turno.desde) / 1000);
  }

  function actualizar() {
    var c = conectado();
    $("r-conectar").textContent = c ? "Desconectar" : conectando() ? "Conectando..." : "Conectar";
    $("r-conectar").disabled = conectando();
    var s = Math.round(restante());
    $("r-estado").textContent = !c ? "sin conexión" : "banco " + (ESTADOS[estadoBanco] || estadoBanco);
    $("r-turno").textContent = !c ? "" : turno.mio
      ? "Tienes el turno, quedan " + Math.floor(s / 60) + ":" + ("0" + (s % 60)).slice(-2)
      : estadoBanco !== "en_linea" ? ""
      : turno.ocupado ? "Otro estudiante tiene el turno" : "El banco está libre";
    $("r-pedir").disabled = !c || turno.mio || turno.ocupado || estadoBanco !== "en_linea";
    $("r-soltar").disabled = !c || !turno.mio;
    ["r-aplicar", "r-inicio", "r-paro"].forEach(function (id) { $(id).disabled = !c || !turno.mio; });
  }

  function dibujar() {
    var col = function (a, i) { return a.map(function (x) { return x[i]; }); };
    var t1 = muestras.length ? muestras[muestras.length - 1][0] : VENTANA, t0 = Math.max(0, t1 - VENTANA);
    var ms = muestras.filter(function (m) { return m[0] >= t0; });
    var ry = G.rango([col(ms, 1), col(ms, 2)], [0, 1]);
    var T = G.ejes(G.lienzo("r-tiempo"), t0, Math.max(t1, t0 + 1), ry[0], ry[1],
      { etiquetaX: "tiempo del banco (s)", etiquetaY: "velocidad (V)" });
    if (ms.length > 1) {
      G.trazar(T, col(ms, 0), col(ms, 1), "#6b7280");
      G.trazar(T, col(ms, 0), col(ms, 2), "#1f6fd1");
    }
    G.leyenda(T, [["referencia", "#6b7280"], ["medida del banco", "#1f6fd1"]]);
    var ru = G.rango([col(ms, 3)], [0]);
    var TA = G.ejes(G.lienzo("r-accion"), t0, Math.max(t1, t0 + 1), ru[0], ru[1],
      { etiquetaX: "tiempo del banco (s)", etiquetaY: "u (V)" });
    if (ms.length > 1) G.trazar(TA, col(ms, 0), col(ms, 3), "#c2410c");
    G.leyenda(TA, [["acción del PID", "#c2410c"]]);
  }

  function cuadro(ahora) {
    if (!visible) return;
    if (turno.mio && conectado() && ahora - ultimoLatido > LATIDO_MS) {
      ultimoLatido = ahora;
      enviar("ESTADO?");
    }
    if (ahora - ultimoDibujo > 200) { ultimoDibujo = ahora; dibujar(); actualizar(); }
    requestAnimationFrame(cuadro);
  }

  function iniciar() {
    var guardado = function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } };
    $("r-url").value = guardado("remoto.url") || CONFIG.url || "";
    $("r-banco").value = guardado("remoto.banco") || CONFIG.banco || "banco1";
    if (!raiz.mqtt) $("r-aviso").textContent = "Falta web/vendor/mqtt.min.js.";
    $("r-conectar").addEventListener("click", function () { if (conectado()) desconectar(); else conectar(); });
    $("r-pedir").addEventListener("click", function () { enviar("PEDIR"); });
    $("r-soltar").addEventListener("click", function () { enviar("PARO"); enviar("SOLTAR"); });
    $("r-aplicar").addEventListener("click", function () { ordenesDelExperimento().forEach(enviar); });
    $("r-inicio").addEventListener("click", function () { muestras = []; enviar("INICIO"); });
    $("r-paro").addEventListener("click", function () { enviar("PARO"); });
    $("r-ref").addEventListener("input", function () { $("r-ref-v").textContent = G.fmt(this.value, 1) + " V"; });
    $("r-ref-v").textContent = G.fmt($("r-ref").value, 1) + " V";
    var freno = function () { var x = Number($("r-freno").value); $("r-freno-v").textContent = x ? String(x) : "sin freno"; };
    $("r-freno").addEventListener("input", freno);
    freno();
    window.addEventListener("pagehide", desconectar);
    setInterval(bombear, ESPACIO_MS);
    actualizar();
    return Promise.resolve();
  }

  function mostrar() {
    if (!visible) { visible = true; requestAnimationFrame(cuadro); }
  }
  function ocultar() { visible = false; }

  raiz.PestanaRemoto = { iniciar: iniciar, mostrar: mostrar, ocultar: ocultar, huella: huella };
})(this);
