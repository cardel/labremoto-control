// Ingreso con Google o GitHub para la pestaña Motor con freno remoto.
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
    "auth/user-disabled": "Esta cuenta está desactivada."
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
    var P = raiz.firebase.auth;
    return sesion.signInWithPopup(servicio === "github" ? new P.GithubAuthProvider() : new P.GoogleAuthProvider());
  }

  function salir() { return sesion ? sesion.signOut() : Promise.resolve(); }

  function permiso() {
    return sesion && sesion.currentUser ? sesion.currentUser.getIdToken() : Promise.resolve(null);
  }

  function mensaje(e) {
    return MENSAJES[e && e.code] || (e && e.code ? "No se pudo entrar. Intenta de nuevo." : String((e && e.message) || e));
  }

  raiz.Ingreso = { abrir: abrir, entrar: entrar, salir: salir, permiso: permiso, mensaje: mensaje };
})(this);
