// Prácticas de la pestaña Motor con freno remoto, exportación a CSV y métricas
// de la respuesta al escalón. Módulo sin DOM: corre en el navegador
// (window.Practicas) y en Node (require). Las muestras son arreglos
// [t_s, ref, y, u] como las que guarda js/remoto.js.
(function (raiz) {
  "use strict";

  var MIN_POST = 20;        // muestras mínimas desde el escalón, contando la primera con la nueva referencia
  var UMBRAL_CERO = 0.01;   // por debajo de este valor final (V) el porcentaje no tiene sentido
  var TOL_REF = 1e-9;       // cambio mínimo de la referencia que cuenta como escalón
  var BANDA = 0.02;         // banda de establecimiento, como fracción del valor final

  // Número con punto decimal y hasta 6 decimales, sin ceros sobrantes.
  function numero(x) {
    var v = Number(x);
    if (!isFinite(v)) return "";
    return String(Number(v.toFixed(6)));
  }

  function csv(muestras) {
    var s = "t_s,ref_V,y_V,u_V\n";
    (muestras || []).forEach(function (m) {
      s += numero(m[0]) + "," + numero(m[1]) + "," + numero(m[2]) + "," + numero(m[3]) + "\n";
    });
    return s;
  }

  // Métricas del último escalón de referencia. El valor final es la media del
  // último 10 % de las muestras posteriores al escalón. El sobrepico se mide
  // en el sentido del escalón y como porcentaje del valor final, así que sirve
  // con escalones negativos. El establecimiento se cuenta desde la primera
  // muestra con la nueva referencia hasta la última vez que la salida está
  // fuera de la banda del 2 %, o de `resolucion` voltios si es mayor: la medida
  // avanza a saltos y una banda más angosta que un salto no se cumpliría nunca. Devuelve null si hay menos de 20 muestras desde
  // el escalón o si el valor final es casi 0.
  function metricas(muestras, resolucion) {
    if (!muestras || muestras.length < 2) return null;
    var n = muestras.length, k = -1, i;
    for (i = n - 1; i >= 1; i--) {
      if (Math.abs(muestras[i][1] - muestras[i - 1][1]) > TOL_REF) { k = i; break; }
    }
    if (k < 0) return null;
    var post = muestras.slice(k), m = post.length;
    if (m < MIN_POST) return null;

    var cola = Math.max(1, Math.floor(m * 0.1)), suma = 0;
    for (i = m - cola; i < m; i++) suma += post[i][2];
    var vf = suma / cola;
    if (!isFinite(vf) || Math.abs(vf) < UMBRAL_CERO) return null;

    var signo = vf > 0 ? 1 : -1, pico = 0, ultimo = -1, banda = Math.max(BANDA * Math.abs(vf), resolucion || 0);
    for (i = 0; i < m; i++) {
      var e = post[i][2] - vf;
      if (signo * e > pico) pico = signo * e;
      if (Math.abs(e) > banda + 1e-9) ultimo = i;
    }
    var est = ultimo < 0 ? 0 : ultimo === m - 1 ? Infinity : post[ultimo + 1][0] - post[0][0];
    return {
      valorFinal: vf,
      sobrepico_pct: pico / Math.abs(vf) * 100,
      establecimiento_s: est,
      errorFinal_V: post[m - 1][1] - vf
    };
  }

  // Prácticas del banco. Cada número sale de tesis-2010.txt, en la página
  // impresa que indica `pagina`. El banco solo genera escalones con retardo de
  // 1 s y no tiene el filtro: no hay prácticas con senoidales ni de filtro.
  var LISTA = [
    {
      id: "modelado_escalon",
      titulo: "Modelado en lazo abierto con escalón de 1 V",
      objetivo: "Ver la respuesta del motor a un escalón de 1 V sin controlador, la medición con la que la tesis identificó su modelo.",
      pasos: [
        "Conecta el banco y pide el turno.",
        "Pulsa Enviar el experimento. En lazo abierto el PID no actúa.",
        "Pulsa INICIO. El banco aplica la referencia con un retardo de 1 s.",
        "Observa unos 5 s de respuesta y mira la línea de métricas.",
        "Descarga el CSV si quieres ajustar tu propio modelo."
      ],
      ajustes: { modo: "ABIERTO", medida: "TESIS", kp: 0.03, ki: 0.25, kd: 0, ref: 1, freno: 0 },
      comparar: "La tesis midió con un escalón de 1 V con retardo de 1 s durante 5 s (p. 36) y obtuvo un modelo de tercer orden con dos ceros, cuyo comportamiento es bastante similar al del proceso real (p. 37). La tabla 4 (p. 35) da 2340,8 Hz en la salida del codificador para 1 V de entrada. Con la escala de 500 Hz por voltio (p. 63) son 4,68 V, para comparar con tu valor final.",
      pagina: "35 a 37 y 63"
    },
    {
      id: "pid_velocidad_tesis",
      titulo: "Control PID de velocidad del experimento de la tesis",
      objetivo: "Cerrar el lazo de velocidad con las ganancias que la tesis usó para comparar el proceso real, la emulación y la simulación.",
      pasos: [
        "Conecta el banco y pide el turno.",
        "Pulsa Enviar el experimento y luego INICIO.",
        "Lee en la línea de métricas el sobrepico, el establecimiento y el error final.",
        "Prueba otras ganancias y observa cuánto cambian."
      ],
      ajustes: { modo: "VELOCIDAD", medida: "TESIS", kp: 0.03, ki: 0.25, kd: 0, ref: 1, freno: 0 },
      comparar: "El experimento de la tesis es un escalón de 1 V con Kp = 0,03, Ki = 0,25 y Kd = 0 (p. 82). La tesis dice que los resultados del proceso real, el emulado y el simulado son similares (p. 83) y que el servosistema presenta mucho ruido por la carga resonante y por el codificador (p. 85). No publica cifras de sobrepico ni de establecimiento: compara la forma de la curva y el ruido.",
      pagina: "82, 83 y 85"
    },
    {
      id: "medida_contador",
      titulo: "Medida de la velocidad con el contador de la tesis",
      objetivo: "Ver cómo la medida por conteo de flancos afecta la lectura del lazo y compararla con la cuadratura.",
      pasos: [
        "Conecta el banco y pide el turno.",
        "Con la medida del contador de la tesis, pulsa Enviar el experimento y luego INICIO. Descarga el CSV al terminar.",
        "Cambia la medida a Cuadratura x4, pulsa Enviar el experimento y luego INICIO.",
        "Compara el ruido de la velocidad medida y los cambios de u entre las dos corridas."
      ],
      ajustes: { modo: "VELOCIDAD", medida: "TESIS", kp: 0.03, ki: 0.25, kd: 0, ref: 1, freno: 0 },
      comparar: "La tesis describe un contador de flancos con refresco de 100 Hz, con cuenta mínima de 2 y máxima de 50, que se divide entre 5 (p. 63), y señala que el conteo presenta bastante ruido a altas velocidades (p. 64). No compara con la cuadratura, así que esa diferencia es un resultado tuyo.",
      pagina: "63 y 64"
    },
    {
      id: "freno_lazo_abierto",
      titulo: "Efecto del freno sobre la velocidad máxima",
      objetivo: "Medir cuánto baja la velocidad del motor cuando aumenta el freno, en lazo abierto.",
      pasos: [
        "Conecta el banco y pide el turno.",
        "Con freno 1, pulsa Enviar el experimento y luego INICIO. Anota el valor final.",
        "Repite con freno 5 y con freno 10.",
        "Grafica la velocidad contra el freno y compárala con la tabla 6."
      ],
      ajustes: { modo: "ABIERTO", medida: "TESIS", kp: 0.03, ki: 0.25, kd: 0, ref: 2, freno: 1 },
      comparar: "La tabla 6 (p. 40) da la máxima salida con entrada positiva: 6,27 V con freno 1, 1,26 V con freno 5 y 0,45 V con freno 10. La tesis midió esos máximos variando la velocidad y los ajustó con la ecuación (8). El modelo del banco sigue esa ecuación, que da 7,09 V, 1,15 V y 0,53 V. Con el equipo real la tesis advierte que no se debe dejar mucho tiempo el disturbio (p. 41).",
      pagina: "40 y 41"
    },
    {
      id: "freno_con_pid",
      titulo: "Rechazo del freno con el PID de velocidad",
      objetivo: "Ver si el lazo de velocidad conserva la referencia cuando el freno limita la velocidad máxima.",
      pasos: [
        "Conecta el banco y pide el turno.",
        "Con freno 5, pulsa Enviar el experimento y luego INICIO. Espera unos 40 s y mira el error final.",
        "Sube el freno a 10, pulsa Enviar el experimento y luego INICIO. Espera lo mismo y mira qué hace u.",
        "Explica por qué u sigue creciendo aunque la velocidad ya no cambie."
      ],
      ajustes: { modo: "VELOCIDAD", medida: "TESIS", kp: 0.03, ki: 0.25, kd: 0, ref: 1, freno: 5 },
      comparar: "La tesis no hace este experimento con PID. La tabla 6 (p. 40) indica que el máximo que alcanza el motor es 1,26 V con freno 5 y 0,45 V con freno 10. Con una referencia de 1 V (p. 82), el primero deja margen y el segundo no la alcanza, así que se espera un error que baja despacio con freno 5 y uno que no desaparece con freno 10.",
      pagina: "40 y 82"
    },
    {
      id: "escalon_negativo",
      titulo: "Escalón negativo: el motor real y el modelo",
      objetivo: "Comparar los dos sentidos de giro en el banco y en las mediciones de la tesis.",
      pasos: [
        "Conecta el banco y pide el turno.",
        "Con referencia -1, pulsa Enviar el experimento y luego INICIO. Anota el valor final.",
        "Cambia la referencia a 1, pulsa Enviar el experimento y luego INICIO.",
        "Compara las dos magnitudes entre sí y con las de la tesis.",
        "Propón qué habría que agregar al modelo para que gire distinto en cada sentido."
      ],
      ajustes: { modo: "ABIERTO", medida: "TESIS", kp: 0.03, ki: 0.25, kd: 0, ref: -1, freno: 0 },
      comparar: "La tabla 4 (p. 35) da una frecuencia de salida de 2340,8 Hz con 1 V de entrada y de 2530,4 Hz con -1 V, es decir, 4,68 V y 5,06 V con la escala de 500 Hz por voltio (p. 63). El modelo del banco es simétrico y no reproduce esa diferencia.",
      pagina: "35 y 63"
    }
  ];

  var api = { csv: csv, metricas: metricas, LISTA: LISTA };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else raiz.Practicas = api;
})(this);
