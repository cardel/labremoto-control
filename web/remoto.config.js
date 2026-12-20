// Configuración de la pestaña Remoto. Solo lleva datos públicos: la dirección del
// broker, el nombre del banco y la configuración web de Firebase, que cada
// navegador necesita para entrar con una cuenta. Nunca lleva contraseñas, que
// el estudiante escribe en la página. La dirección sale de la página Overview
// del despliegue Serverless de EMQX: wss://<servidor>:8084/mqtt.
window.REMOTO_CONFIG = {
  url: "wss://r7f6f1f1.aka.us-east-1.emqxsl.com:8084/mqtt",
  banco: "banco1",
  usuario: "estudiante",
  servicios: ["google", "github"],
  firebase: {
    apiKey: "AIzaSyC776zn2KpU5pzKOEAxt_lONGYLkqFz1W4",
    authDomain: "flp-viewer-ayuda-cardel-f072c.firebaseapp.com",
    projectId: "flp-viewer-ayuda-cardel-f072c"
  }
};
