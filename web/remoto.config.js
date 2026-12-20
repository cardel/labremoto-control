// Configuración de la pestaña Remoto. Solo lleva la dirección pública del
// broker y el nombre del banco; nunca usuarios ni contraseñas, que el
// estudiante escribe en la página. La dirección sale de la página Overview
// del despliegue Serverless de EMQX: wss://<servidor>:8084/mqtt.
window.REMOTO_CONFIG = {
  url: "wss://r7f6f1f1.aka.us-east-1.emqxsl.com:8084/mqtt",
  banco: "banco1"
};
