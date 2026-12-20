// Ingreso con una cuenta de Google, GitHub o Microsoft para la pestaña Motor con freno remoto.
// Firebase (web/vendor/firebase-*.js) se carga solo al abrir esa pestaña. La
// página no decide quién entra: manda al banco el permiso que firma Firebase y
// el banco lo comprueba (src/labremoto/identidad.py).
(function (raiz) {
  "use strict";
  var ARCHIVOS = ["vendor/firebase-app-compat.js", "vendor/firebase-auth-compat.js"];
  var MENSAJES = {
    "auth/popup-closed-by-user": "Cerraste la ventana antes de terminar.",
    "auth/cancelled-popup-request": "Cerraste la ventana antes de terminar.",
    "auth/popup-blocked": "El navegador bloqueó la ventana de ingreso. Permítela e intenta de nuevo.",
    "auth/account-exists-with-different-credential": "Ya entraste antes con ese correo por el otro servicio. Usa ese.",
    "auth/network-request-failed": "No hay conexión con el servicio de ingreso.",
    "auth/unauthorized-domain": "Esta dirección todavía no está autorizada para el ingreso.",
    "auth/operation-not-allowed": "Este servicio de ingreso todavía no está activo.",
    "auth/user-disabled": "Esta cuenta está desactivada."
  };
  // Los que muestra la página salen de `servicios` en web/remoto.config.js; el banco
  // acepta los de PROVEEDORES en src/labremoto/identidad.py.
  var SERVICIOS = {
    google: { nombre: "Google", crear: function (A) { return new A.GoogleAuthProvider(); } },
    github: { nombre: "GitHub", crear: function (A) { return new A.GithubAuthProvider(); } },
    microsoft: { nombre: "Microsoft", crear: function (A) { return new A.OAuthProvider("microsoft.com"); } }
  };
  var sesion = null, carga = null;

  function cargarArchivo(ruta) {
    return new Promise(function (listo, falla) {
      var s = document.createElement("script");
      s.src = ruta;
      s.onload = listo;
      s.onerror = function () { falla(new Error("No se pudo cargar " + ruta)); };
      document.head.appendChild(s);
    });
  }

  // Llama a alCambiar con el nombre de quien entró, o con null.
  function abrir(config, alCambiar) {
    if (carga) return carga;
    carga = cargarArchivo(ARCHIVOS[0])
      .then(function () { return cargarArchivo(ARCHIVOS[1]); })
      .then(function () {
        raiz.firebase.initializeApp(config);
        sesion = raiz.firebase.auth();
        sesion.languageCode = "es";
        sesion.onAuthStateChanged(function (u) {
          alCambiar(u ? u.displayName || u.email || "tu cuenta" : null);
        });
      });
    carga.catch(function () { carga = null; });
    return carga;
  }

  function entrar(servicio) {
    if (!sesion) return Promise.reject(new Error("El ingreso todavía se está cargando."));
    return sesion.signInWithPopup(SERVICIOS[servicio].crear(raiz.firebase.auth));
  }

  function salir() { return sesion ? sesion.signOut() : Promise.resolve(); }

  function permiso() {
    return sesion && sesion.currentUser ? sesion.currentUser.getIdToken() : Promise.resolve(null);
  }

  function mensaje(e) {
    return MENSAJES[e && e.code] || (e && e.code ? "No se pudo entrar. Intenta de nuevo." : String((e && e.message) || e));
  }

  raiz.Ingreso = { SERVICIOS: SERVICIOS, abrir: abrir, entrar: entrar, salir: salir, permiso: permiso, mensaje: mensaje };
})(this);
