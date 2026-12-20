# Banco remoto con EMQX Serverless

La pestaña *Motor con freno real* de la página manda el experimento a un banco
conectado a un broker MQTT. El broker es un despliegue Serverless de EMQX Cloud,
la página sigue en GitHub Pages y el banco es el ESP32 o, mientras se arma, el
banco virtual de [`scripts/banco_virtual.py`](../scripts/banco_virtual.py), que
corre el firmware de PC con el modelo del motor con freno.

```
navegador (GitHub Pages) --wss:8084--> EMQX Serverless <--mqtts:8883-- banco (ESP32 o banco virtual)
```

El lazo corre en el banco. La red solo lleva órdenes y muestras, así que su
retardo no cambia la estabilidad.

## Límites

Lo que da EMQX Serverless sin pagar, según su
[página de precios](https://docs.emqx.com/en/cloud/latest/price/pricing.html) y la de
[cuotas y límites](https://docs.emqx.com/en/cloud/latest/create/restriction.html),
y lo que usa el banco:

| Recurso | EMQX Serverless | Uso del banco |
|---|---|---|
| Minutos de sesión | 1 millón al mes gratis | el banco conectado todo el mes son unos 44 640; cada estudiante suma los minutos de su turno |
| Tráfico (entra y sale) | 1 GB al mes gratis | unos 19 MB por hora de experimento con muestras cada 20 ms; el banco para al estimar 700 MB |
| Publicaciones por cliente | 10 por segundo | la página manda como mucho 4; el banco publica 4 (una cada 250 ms) |
| Conexiones | 1000 a la vez | un banco y los estudiantes conectados |
| Suscripciones por cliente | 10 | la página usa 3 y el banco 1 |
| Acceso anónimo | no se permite | usuario y contraseña para el banco y para los estudiantes |

Además, el banco aplica sus propias reglas
([`src/labremoto/remoto.py`](../src/labremoto/remoto.py)):

- un estudiante a la vez, turnos de 10 minutos que se sueltan tras 60 s sin órdenes;
- 5 mensajes por segundo por cliente y 8 órdenes por mensaje; lo demás se descarta;
- solo las órdenes del experimento: `PLANTA`, `PPR` y las del modelo no se aceptan
  en el banco real; `REF` hasta 6 V y `MUESTRA` de 20 ms o más;
- cuenta el tráfico del mes en `~/.labremoto/trafico.json` y, al pasar de 700 MB,
  hace `PARO`, suelta el turno y publica `sin_cuota`, antes de que EMQX detenga el
  despliegue.

Con el tope de gasto en 0, EMQX detiene el despliegue al agotar cualquiera de las
dos cuotas, y hay que volver a arrancarlo a mano desde la consola. También lo
detiene tras 30 días seguidos sin clientes conectados.

## Pasos en la consola de EMQX Cloud

1. En el proyecto, **New Deployment** y el plan **Serverless**.
2. Deja **Spend Limit** en `0`, que es el valor por defecto: así solo usa la cuota
   gratuita. Ponle de nombre `labremoto`, revisa el resumen, acepta los términos y
   pulsa **Deploy**. Espera a que el estado diga **Running**.
3. En **Overview** copia la dirección del servidor y descarga el certificado de la
   CA. Los puertos son `8883` (MQTT con TLS) y `8084` (WebSocket con TLS).
4. En **Access Control**, **Client Authentication**, crea dos usuarios:
   - `banco1`, con una contraseña larga que solo conocerá el banco;
   - `estudiante`, con la clave que se da en clase.
5. En **Access Control**, **Client Authorization**, agrega estas reglas. Primero las
   de cada usuario, en la pestaña **Username**:

   | Usuario | Tema | Acción | Permiso |
   |---|---|---|---|
   | `banco1` | `lab/banco1/orden/+` | Subscribe | Allow |
   | `banco1` | `lab/banco1/salida/+` | Publish | Allow |
   | `banco1` | `lab/banco1/turno` | Publish | Allow |
   | `banco1` | `lab/banco1/estado` | Publish | Allow |
   | `estudiante` | `lab/banco1/orden/${clientid}` | Publish | Allow |
   | `estudiante` | `lab/banco1/salida/${clientid}` | Subscribe | Allow |
   | `estudiante` | `lab/banco1/turno` | Subscribe | Allow |
   | `estudiante` | `lab/banco1/estado` | Subscribe | Allow |

   Después, en la pestaña **All Users**, una regla con tema `#`, acción
   **Publish & Subscribe** y permiso **Deny**, para que todo lo demás quede negado.
   Con `${clientid}` cada navegador solo puede mandar órdenes y leer muestras con su
   propio client ID.
6. En **Deployment Settings**, **Billing Method**, confirma que el tope de gasto
   sigue en `0`.
7. En [`web/remoto.config.js`](../web/remoto.config.js) pon
   `url: "wss://<servidor>:8084/mqtt"` con la dirección del paso 3. Es una dirección
   pública; la contraseña no va en el repositorio.

## Correr el banco virtual

En tu computador o en una VM de Google Cloud (sección siguiente):

```bash
pip install -e ".[remoto]"
(cd firmware && pio run -e native)
export EMQX_USUARIO=banco1
read -s EMQX_CLAVE && export EMQX_CLAVE
python3 scripts/banco_virtual.py --host <servidor> --ca <certificado descargado> --banco banco1
```

Luego abre la página, pestaña *Motor con freno real*, conecta con el usuario
`estudiante`, pide el turno, envía el experimento y pulsa INICIO.

## Google Cloud

EMQX reemplaza el broker propio, así que Google Cloud queda para dos cosas.

- **Tener el banco virtual prendido todo el tiempo.** Una VM `e2-micro` en
  `us-central1`, `us-west1` o `us-east1` con disco estándar de 10 GB entra en la capa
  gratuita. La IP externa cuesta USD 0,005 por hora, unos USD 3,65 al mes si queda
  prendida. Para no cobrar nada, el banco virtual puede correr en tu computador
  solo en las sesiones de clase.
- **Un portero con cuenta institucional (fase siguiente).** La API de Serverless no
  administra usuarios, así que el portero no puede crear claves por turno. Puede, en
  cambio, firmar una ficha corta con una clave que comparte con el banco, y el banco
  solo da el turno a quien la presenta. Corre en Cloud Run con
  `--max-instances=1`, que cabe en su capa gratuita de 2 millones de solicitudes al
  mes. Un presupuesto con alertas en Facturación avisa si algo se pasa; no lo
  detiene.

Para la VM: crea la `e2-micro` con Debian, instala `python3-venv`, `g++` y `git`,
clona el repositorio, compila el simulador y corre el banco como servicio de
systemd con la contraseña en un archivo de entorno con permisos `600`, fuera del
repositorio.
