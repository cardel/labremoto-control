// Pestaña Motor con freno remoto: el experimento de la pestaña Servo contra el
// banco virtual (scripts/banco_virtual.py), que corre en un servidor y se
// conecta a un broker MQTT (EMQX Serverless en el diseño de 2026).
// La página no corre el lazo: publica órdenes del protocolo del firmware y
// grafica las líneas M que devuelve el banco. Las reglas del banco (turnos,
// órdenes aceptadas, límites) están en src/labremoto/remoto.py.
//
// Para respetar los límites del broker la página manda como mucho 4 mensajes
// por segundo, junta varias órdenes en un mensaje, no se reconecta sola y no
// guarda la clave del curso: el estudiante la escribe cada vez. El banco solo da
// turno a quien entró con su cuenta (web/js/ingreso.js). La dirección del broker, el
// usuario y el banco salen de web/remoto.config.js y no se muestran.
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
  var AVISOS = {
    "no se pudo comprobar tu cuenta": "La clave del curso es correcta, pero el banco no aceptó tu cuenta. " +
      "Sal de la cuenta y vuelve a entrar. Si sigue igual, avísale al docente: hay que reiniciar el banco."
  };
  // Voltios que salta la lectura de cada medida: una cuenta del contador de la tesis y dos de la cuadratura.
  var RESOLUCION = { TESIS: 0.2, CUAD: 0.1 };
  var VENTANA = 10;            // segundos en la gráfica

  var cliente = null, cid = "", temas = null, visible = false;
  var cola = [], muestras = [], lineas = [];
  // La gráfica guarda 3000 muestras (60 s a 20 ms). La corrida completa, para el CSV y las
  // métricas, se guarda aparte: hasta 30000 muestras, un turno de 10 minutos a 20 ms.
  var corrida = [], CORRIDA_MAX = 30000, CORRIDA_HOLGURA = 1000;
  var ultimoMetricas = 0, claveMetricas = "";
  var turno = { mio: false, ocupado: false, restante: 0, desde: 0 };
  // Lo último que se envió al banco y el modelo de la tesis que corre con esos ajustes (js/comparar.js).
  var enviado = null, modelo = null;
  var persona = null, identificado = false;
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
    $("r-serie").scrollTop = $("r-serie").scrollHeight;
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

  // El permiso va solo en su mensaje y no se muestra en el registro.
  function identificarse() {
    identificado = false;
    if (!CONFIG.firebase) { identificado = true; return; }
    raiz.Ingreso.permiso().then(function (p) {
      if (p && conectado()) cliente.publish(temas.orden, "ENTRAR " + p, { qos: 0 });
    }).catch(function (e) { registrar("Error: " + raiz.Ingreso.mensaje(e)); });
  }

  function alMensaje(tema, carga) {
    var texto = carga.toString();
    if (tema === temas.turno) {
      var p = texto.split(" ");
      turno.ocupado = p[0] === "TURNO";
      turno.mio = turno.ocupado && p[1] === huella(cid);
      if (!turno.mio) enviado = null;  // el banco vuelve a sus ajustes iniciales al cerrar el turno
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
          if (muestras.length && m[0] < muestras[muestras.length - 1][0]) { muestras = []; corrida = []; }
          muestras.push(m);
          if (muestras.length > 3000) muestras.shift();
          corrida.push(m);
          if (corrida.length > CORRIDA_MAX + CORRIDA_HOLGURA) corrida.splice(0, CORRIDA_HOLGURA);
        } else if (l) {
          if (l === "OK ENTRAR") identificado = true;
          // El permiso dura una hora: si venció, se manda uno nuevo.
          if (l === "ERR falta entrar con tu cuenta") identificarse();
          if (l.indexOf("ERR ") === 0) $("r-aviso").textContent = AVISOS[l.slice(4)] || "El banco respondió: " + l.slice(4) + ".";
          else if (l === "OK ENTRAR" || l === "OK PEDIR") $("r-aviso").textContent = "";
          registrar(l);
        }
      });
    }
    actualizar();
  }

  function conectar() {
    if (conectando()) return;
    if (!raiz.mqtt) { registrar("Falta web/vendor/mqtt.min.js."); return; }
    if (!$("r-clave").value) { $("r-aviso").textContent = "Escribe la clave del curso."; return; }
    $("r-aviso").textContent = "";
    cid = idAleatorio();
    var base = "lab/" + (CONFIG.banco || "banco1");
    temas = { orden: base + "/orden/" + cid, salida: base + "/salida/" + cid,
              turno: base + "/turno", estado: base + "/estado" };
    estadoBanco = "sin datos";
    cerrado = false;
    cliente = raiz.mqtt.connect(CONFIG.url, {
      clientId: cid, username: CONFIG.usuario, password: $("r-clave").value,
      clean: true, keepalive: 60, connectTimeout: 10000, reconnectPeriod: 0, protocolVersion: 4
    });
    $("r-clave").value = "";
    registrar("Conectando...");
    cliente.on("connect", function () {
      cliente.subscribe([temas.salida, temas.turno, temas.estado], { qos: 0 }, identificarse);
      registrar("Conectado.");
      actualizar();
    });
    cliente.on("message", alMensaje);
    cliente.on("error", function (e) {
      // 4 y 5 son los códigos de MQTT 3.1.1 para usuario o clave errados y para falta de permiso.
      $("r-aviso").textContent = e && (e.code === 4 || e.code === 5)
        ? "La clave del curso no es correcta." : "No se pudo conectar con el banco. Intenta de nuevo.";
    });
    cliente.on("close", function () {
      registrar("Desconectado.");
      cerrado = true;
      identificado = false;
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

  function ajustesDelExperimento() {
    var n = function (id) { return Number($(id).value); };
    return { modo: $("r-modo").value, kp: n("r-kp"), ki: n("r-ki"), kd: n("r-kd"), ref: n("r-ref"),
      freno: n("r-freno"), retardo: 1 };
  }

  // Cambiar los ajustes en mitad de una corrida deja sin sentido la comparación hasta el próximo INICIO.
  function enviarExperimento() {
    ordenesDelExperimento().forEach(enviar);
    enviado = ajustesDelExperimento();
    modelo = null;
  }

  function iniciarExperimento() {
    muestras = []; corrida = [];
    modelo = enviado && raiz.Comparar ? raiz.Comparar.crear(raiz.MODELOS, raiz.LabSim, enviado) : null;
    enviar("INICIO");
  }

  function enPosicion() { return (modelo || enviado || ajustesDelExperimento()).modo === "POSICION"; }
  function comparando() { return !!modelo && $("r-comparar").checked; }

  function restante() {
    return Math.max(0, turno.restante - (performance.now() - turno.desde) / 1000);
  }

  function ingresado() { return !CONFIG.firebase || !!persona; }

  // Primero la cuenta, después la clave del curso y, ya conectado, el experimento.
  function mostrarPasos(c) {
    var dentro = ingresado();
    $("r-ingreso").hidden = dentro;
    $("r-cuenta").hidden = !persona;
    $("r-sesion").hidden = !dentro;
    $("r-conexion").hidden = !dentro || c;
    $("r-mesa").hidden = !dentro || !c;
    $("r-resultados").hidden = !dentro;
    $("r-mensajes").hidden = !dentro;
    $("r-guia").hidden = !dentro || !practicaActual();
  }

  function actualizar() {
    var c = conectado();
    mostrarPasos(c);
    $("r-conectar").textContent = c ? "Desconectar" : conectando() ? "Conectando..." : "Conectar";
    $("r-conectar").disabled = conectando() || !ingresado();
    var s = Math.round(restante());
    $("r-estado").textContent = !c ? "sin conexión" : "banco " + (ESTADOS[estadoBanco] || estadoBanco);
    $("r-turno").textContent = !c ? "" : turno.mio
      ? "Tienes el turno, quedan " + Math.floor(s / 60) + ":" + ("0" + (s % 60)).slice(-2)
      : estadoBanco !== "en_linea" ? ""
      : turno.ocupado ? "Otro estudiante tiene el turno" : "El banco está libre";
    $("r-pedir").disabled = !c || !identificado || turno.mio || turno.ocupado || estadoBanco !== "en_linea";
    $("r-soltar").disabled = !c || !turno.mio;
    ["r-aplicar", "r-inicio", "r-paro"].forEach(function (id) { $(id).disabled = !c || !turno.mio; });
    $("r-csv").disabled = !corrida.length || !raiz.Practicas;
  }

  function dibujar() {
    if ($("r-resultados").hidden) return;
    var col = function (a, i) { return a.map(function (x) { return x[i]; }); };
    var t1 = muestras.length ? muestras[muestras.length - 1][0] : VENTANA, t0 = Math.max(0, t1 - VENTANA);
    var ms = muestras.filter(function (m) { return m[0] >= t0; });
    var sim = [];
    if (comparando() && muestras.length) {
      modelo.avanzar(t1);
      sim = modelo.muestras.filter(function (m) { return m[0] >= t0 && m[0] <= t1; });
    }
    var ry = G.rango([col(ms, 1), col(ms, 2), col(sim, 1)], [0, 1]);
    var T = G.ejes(G.lienzo("r-tiempo"), t0, Math.max(t1, t0 + 1), ry[0], ry[1],
      { etiquetaX: "tiempo del banco (s)", etiquetaY: enPosicion() ? "posición (V·s)" : "velocidad (V)" });
    var items = [["referencia", "#6b7280"], ["medida del banco", "#1f6fd1"]];
    if (ms.length > 1) {
      G.trazar(T, col(ms, 0), col(ms, 1), "#6b7280");
      G.trazar(T, col(ms, 0), col(ms, 2), "#1f6fd1");
    }
    if (sim.length > 1) {
      G.trazar(T, col(sim, 0), col(sim, 1), "#16a34a", { guiones: [5, 3] });
      items.push(["modelo de la tesis", "#16a34a"]);
    }
    G.leyenda(T, items);
    var ru = G.rango([col(ms, 3)], [0]);
    var TA = G.ejes(G.lienzo("r-accion"), t0, Math.max(t1, t0 + 1), ru[0], ru[1],
      { etiquetaX: "tiempo del banco (s)", etiquetaY: "u (V)" });
    if (ms.length > 1) G.trazar(TA, col(ms, 0), col(ms, 3), "#c2410c");
    G.leyenda(TA, [["acción del PID", "#c2410c"]]);
  }

  function practicaActual() {
    var id = $("r-practica").value, hallada = null;
    if (raiz.Practicas) raiz.Practicas.LISTA.forEach(function (p) { if (p.id === id) hallada = p; });
    return hallada;
  }

  // La guía se arma con textContent: nada de lo que viene de la lista se interpreta como HTML.
  function mostrarGuia(p) {
    $("r-guia").hidden = !p;
    if (!p) return;
    $("r-guia-titulo").textContent = p.titulo;
    $("r-guia-objetivo").textContent = p.objetivo;
    var ol = $("r-guia-pasos");
    while (ol.firstChild) ol.removeChild(ol.firstChild);
    p.pasos.forEach(function (paso) {
      var li = document.createElement("li");
      li.textContent = paso;
      ol.appendChild(li);
    });
    $("r-guia-comparar").textContent = "Compara con la tesis (páginas impresas " + p.pagina + "): " + p.comparar;
  }

  function elegirPractica() {
    var p = practicaActual();
    mostrarGuia(p);
    if (!p) return;
    var a = p.ajustes;
    $("r-modo").value = a.modo;
    $("r-medida").value = a.medida;
    $("r-kp").value = a.kp;
    $("r-ki").value = a.ki;
    $("r-kd").value = a.kd;
    $("r-ref").value = a.ref;
    $("r-freno").value = a.freno;
    ["r-ref", "r-freno"].forEach(function (id) { $(id).dispatchEvent(new Event("input")); });
  }

  function textoMetricas(m) {
    if (!m) return "Métricas: hacen falta un escalón de referencia y 20 muestras desde el escalón.";
    return "Con las muestras recibidas: valor final " + G.fmt(m.valorFinal, 3) + " V, sobrepico " +
      G.fmt(m.sobrepico_pct, 1) + " %, establecimiento " +
      (isFinite(m.establecimiento_s) ? G.fmt(m.establecimiento_s, 2) + " s" : "no se establece") +
      ", error final " + G.fmt(m.errorFinal_V, 3) + " V.";
  }

  // Se llama desde cuadro() como mucho una vez por segundo y solo si llegaron muestras nuevas.
  function calcularMetricas() {
    if (!raiz.Practicas) return;
    var clave = corrida.length + ":" + (corrida.length ? corrida[corrida.length - 1][0] : 0);
    if (clave === claveMetricas) return;
    claveMetricas = clave;
    $("r-metricas").textContent = textoMetricas(raiz.Practicas.metricas(corrida, RESOLUCION[$("r-medida").value]));
  }

  function calcularDiferencia() {
    var d = null, unidad = enPosicion() ? " V·s" : " V";
    if (comparando() && corrida.length && modelo.avanzar(corrida[corrida.length - 1][0])) {
      d = raiz.Comparar.diferencia(corrida, modelo, 1);
    }
    $("r-diferencia").textContent = !$("r-comparar").checked ? ""
      : d ? "Diferencia con el modelo de la tesis desde el escalón: " + G.fmt(d.rms, 3) + unidad + " en promedio (RMS) y " +
        G.fmt(d.max, 2) + unidad + " como máximo."
      : modelo ? "" : "Para comparar, envía el experimento y pulsa INICIO.";
  }

  function descargarCsv() {
    if (!corrida.length || !raiz.Practicas) return;
    var blob = new Blob([raiz.Practicas.csv(corrida)], { type: "text/csv;charset=utf-8" });
    var url = URL.createObjectURL(blob), a = document.createElement("a");
    a.href = url;
    a.download = "banco_" + ($("r-practica").value || "libre") + ".csv";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  function iniciarPracticas() {
    var sel = $("r-practica");
    if (raiz.Practicas) {
      raiz.Practicas.LISTA.forEach(function (p) {
        var o = document.createElement("option");
        o.value = p.id;
        o.textContent = p.titulo;
        sel.appendChild(o);
      });
    } else {
      sel.disabled = true;
    }
    sel.addEventListener("change", elegirPractica);
    $("r-csv").addEventListener("click", descargarCsv);
    $("r-metricas").textContent = textoMetricas(null);
  }

  function cuadro(ahora) {
    if (!visible) return;
    if (turno.mio && conectado() && ahora - ultimoLatido > LATIDO_MS) {
      ultimoLatido = ahora;
      enviar("ESTADO?");
    }
    if (ahora - ultimoDibujo > 200) { ultimoDibujo = ahora; dibujar(); actualizar(); }
    if (ahora - ultimoMetricas >= 1000) { ultimoMetricas = ahora; calcularMetricas(); calcularDiferencia(); }
    requestAnimationFrame(cuadro);
  }

  function alCambiarCuenta(nombre) {
    persona = nombre;
    $("r-persona").textContent = nombre || "";
    if (!nombre) {
      if (conectado()) desconectar();
      // Quien entre después en este navegador no ve la corrida anterior.
      muestras = []; corrida = []; lineas = []; enviado = modelo = null;
      $("r-serie").textContent = "";
      $("r-clave").value = "";
    }
    actualizar();
  }

  function prepararIngreso() {
    if (!CONFIG.firebase) return;
    raiz.Ingreso.abrir(CONFIG.firebase, alCambiarCuenta).then(permitirIngreso)
      .catch(function (e) { $("r-ingreso-aviso").textContent = raiz.Ingreso.mensaje(e); });
  }

  function crearBotonesDeIngreso() {
    if (!CONFIG.firebase) return;
    (CONFIG.servicios || ["google"]).forEach(function (s) {
      var b = document.createElement("button");
      b.id = "r-" + s;
      b.type = "button";
      b.disabled = true;
      b.textContent = "Entrar con " + raiz.Ingreso.SERVICIOS[s].nombre;
      b.addEventListener("click", function () { entrar(s); });
      $("r-servicios").appendChild(b);
    });
  }

  function permitirIngreso() {
    Array.prototype.forEach.call($("r-servicios").children, function (b) { b.disabled = !$("r-acepto").checked; });
  }

  function entrar(servicio) {
    $("r-ingreso-aviso").textContent = "";
    raiz.Ingreso.entrar(servicio).catch(function (e) { $("r-ingreso-aviso").textContent = raiz.Ingreso.mensaje(e); });
  }

  // Las ecuaciones de #r-modelo están en LaTeX en la página; sin KaTeX se lee el LaTeX.
  function dibujarEcuaciones() {
    if (!raiz.katex) return;
    Array.prototype.forEach.call(document.querySelectorAll("#r-modelo .tex"), function (e) {
      raiz.katex.render(e.textContent, e, { displayMode: e.tagName === "DIV", throwOnError: false });
    });
  }

  function iniciar() {
    dibujarEcuaciones();
    crearBotonesDeIngreso();
    $("r-acepto").addEventListener("change", permitirIngreso);
    $("r-salir").addEventListener("click", function () { raiz.Ingreso.salir(); });
    if (!raiz.mqtt) $("r-aviso").textContent = "Falta web/vendor/mqtt.min.js.";
    $("r-conectar").addEventListener("click", function () { if (conectado()) desconectar(); else conectar(); });
    $("r-clave").addEventListener("keydown", function (e) { if (e.key === "Enter") conectar(); });
    $("r-pedir").addEventListener("click", function () { enviar("PEDIR"); });
    $("r-soltar").addEventListener("click", function () { enviar("PARO"); enviar("SOLTAR"); });
    $("r-aplicar").addEventListener("click", enviarExperimento);
    $("r-inicio").addEventListener("click", iniciarExperimento);
    $("r-paro").addEventListener("click", function () { enviar("PARO"); });
    $("r-ref").addEventListener("input", function () { $("r-ref-v").textContent = G.fmt(this.value, 1) + " V"; });
    $("r-ref-v").textContent = G.fmt($("r-ref").value, 1) + " V";
    var freno = function () { var x = Number($("r-freno").value); $("r-freno-v").textContent = x ? String(x) : "sin freno"; };
    $("r-freno").addEventListener("input", freno);
    freno();
    iniciarPracticas();
    window.addEventListener("pagehide", desconectar);
    setInterval(bombear, ESPACIO_MS);
    actualizar();
    return Promise.resolve();
  }

  function mostrar() {
    if (!visible) { visible = true; prepararIngreso(); requestAnimationFrame(cuadro); }
  }
  function ocultar() { visible = false; }

  raiz.PestanaRemoto = { iniciar: iniciar, mostrar: mostrar, ocultar: ocultar, huella: huella };
})(this);
