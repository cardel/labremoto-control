// Configuración de la pestaña Remoto. Solo lleva datos públicos: la dirección del
// broker, el nombre del banco y la configuración web de Firebase, que cada
// navegador necesita para entrar con una cuenta. Nunca lleva contraseñas, que
// el estudiante escribe en la página. La dirección sale de la página Overview
// del despliegue Serverless de EMQX: wss://<servidor>:8084/mqtt.
window.REMOTO_CONFIG = {
  url: "wss://r7f6f1f1.aka.us-east-1.emqxsl.com:8084/mqtt",
  banco: "banco1",
  usuario: "estudiante",
  // Los que estén activos en Firebase: "google", "github", "microsoft".
  servicios: ["google", "github"],
  firebase: {
    apiKey: "AIzaSyDaGJ5dCJxUpnzNubg4V1fbJPVG-p4qSs8",
    authDomain: "labremoto-cardel.firebaseapp.com",
    projectId: "labremoto-cardel"
  }
};
