# Laboratorio remoto con EMQX Serverless

La pestaña *Motor con freno remoto* de la página manda el experimento a un banco
que corre en un servidor y no en el navegador: el banco virtual de
[`scripts/banco_virtual.py`](../scripts/banco_virtual.py), que es el firmware del
laboratorio compilado para PC, con la misma `lib/labcore` y el modelo del motor con
freno, detrás de un broker MQTT. El broker es un despliegue Serverless de EMQX
Cloud y la página sigue en GitHub Pages.

```
navegador (GitHub Pages) --wss:8084--> EMQX Serverless <--mqtts:8883-- banco virtual (Google Cloud o un computador)
```

El lazo corre en el banco. La red solo lleva órdenes y muestras, así que su
retardo no cambia la estabilidad, como en el laboratorio remoto de la tesis.

## Límites

Lo que da EMQX Serverless sin pagar, según su
[página de precios](https://docs.emqx.com/en/cloud/latest/price/pricing.html) y la de
[cuotas y límites](https://docs.emqx.com/en/cloud/latest/create/restriction.html),
y lo que usa el banco:

| Recurso | EMQX Serverless | Uso del banco |
|---|---|---|
| Minutos de sesión | 1 millón al mes gratis | el banco conectado todo el mes son unos 44 640; cada estudiante suma los minutos de su turno |
| Tráfico (entra y sale) | 1 GB al mes gratis | unos 19 MB por hora de experimento con muestras cada 20 ms; el banco para al estimar 700 MB |
| Publicaciones por cliente | 10 por segundo | la página manda como mucho 4; el banco publica 4 con muestras (una cada 250 ms) y, contando avisos y respuestas, no pasa de 9 |
| Conexiones | 1000 a la vez | un banco y los estudiantes conectados |
| Suscripciones por cliente | 10 | la página usa 3 y el banco 1 |
| Acceso anónimo | no se permite | usuario y contraseña para el banco y para los estudiantes |

Además, el banco aplica sus propias reglas
([`src/labremoto/remoto.py`](../src/labremoto/remoto.py)):

- un estudiante a la vez, turnos de 10 minutos que se sueltan tras 60 s sin órdenes;
- 5 mensajes por segundo por cliente y 8 órdenes por mensaje; lo demás se descarta;
- solo las órdenes del experimento (`PLANTA` no se acepta), con un rango para cada
  número: `REF` hasta 6 V, `MUESTRA` de 20 ms a 1 s y los demás en `RANGOS`;
- al terminar un turno para el motor y vuelve a los ajustes iniciales, para que el
  estudiante siguiente no herede los del anterior;
- solo da turno a quien entró con su cuenta, con 30 minutos al día por persona, 6 horas
  al día entre todos y 2 minutos de espera entre dos turnos de la misma persona (ver *Cuentas de los estudiantes*);
- cuenta el tráfico del mes en `~/.labremoto/trafico.json` y, al pasar de 700 MB,
  hace `PARO`, suelta el turno y publica `sin_cuota`, antes de que EMQX detenga el
  despliegue.

Con el tope de gasto en 0, EMQX detiene el despliegue al agotar cualquiera de las
dos cuotas, y hay que volver a arrancarlo a mano desde la consola. También lo
detiene tras 30 días seguidos sin clientes conectados.

## Cuentas de los estudiantes

Hay dos controles. La clave del curso (usuario `estudiante`) abre la conexión con el
broker, y la cuenta personal da derecho al turno:

1. La página pide el consentimiento y abre el ingreso de Firebase
   ([`web/js/ingreso.js`](../web/js/ingreso.js)).
2. Al conectarse manda `ENTRAR <permiso>`, donde el permiso es el que firma Firebase y dura
   una hora.
3. El banco comprueba la firma con las claves públicas de Google, el proyecto, la
   vigencia y el proveedor ([`src/labremoto/identidad.py`](../src/labremoto/identidad.py)).
   Sin eso, `PEDIR` responde `ERR falta entrar con tu cuenta`.
4. Al cerrar cada turno anota la hora, la duración, el nombre y el correo en
   `~/.labremoto/turnos.csv`, con permisos `600`, en el equipo donde corre el banco.

El proyecto de Firebase es `labremoto-cardel`, solo para este laboratorio. No tiene cuenta de
facturación, así que no puede generar cobros. El dominio de la página tiene que estar en
**Authentication**, **Settings**, **Authorized domains** de la consola de Firebase. Al
arrancar, el banco recupera del registro de turnos lo que cada persona usó en el día.
`--minutos-persona` y `--horas-dia` cambian los topes.

### Agregar otro servicio de ingreso

La página y el banco ya saben entrar con Google, GitHub y Microsoft. Para activar uno:

1. Registra una aplicación en el servicio. En GitHub es **Settings**, **Developer settings**,
   **OAuth Apps**; en Microsoft, **App registrations** del centro de administración de Entra.
   La dirección de retorno es `https://labremoto-cardel.firebaseapp.com/__/auth/handler`.
2. En Firebase, **Authentication**, **Sign-in method**, activa el servicio y escribe allí el
   identificador y el secreto de la aplicación. El secreto no va en el repositorio.
3. Agrega el servicio a `servicios` en [`web/remoto.config.js`](../web/remoto.config.js).

Para un servicio distinto de esos tres hay que agregarlo también a `SERVICIOS` en
`web/js/ingreso.js` y a `PROVEEDORES` en `src/labremoto/identidad.py`. Cada servicio nuevo le
da a una misma persona otra cuenta y otros 30 minutos; el tope de 6 horas al día entre
todos se mantiene.

`--sin-identidad` quita este control y es solo para probar con un broker local.

## Pasos en la consola de EMQX Cloud

1. En el proyecto, **New Deployment** y el plan **Serverless**.
2. Deja **Spend Limit** en `0`, que es el valor por defecto: así solo usa la cuota
   gratuita. Ponle de nombre `labremoto`, revisa el resumen, acepta los términos y
   pulsa **Deploy**. Espera a que el estado diga **Running**.
3. En **Overview** copia la dirección del servidor. Los puertos son `8883` (MQTT con
   TLS) y `8084` (WebSocket con TLS). El certificado lo firma una autoridad pública
   (DigiCert, comprobado el 20 de diciembre de 2026), así que el banco lo valida con
   los certificados del sistema. La opción `--ca` queda para un broker propio.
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
   **Publish & Subscribe** y permiso **Deny**. EMQX permite por defecto lo que no
   tiene regla, y esta última niega todo lo demás.
   Con `${clientid}` cada navegador solo puede mandar órdenes y leer muestras con su
   propio client ID.
6. En **Deployment Settings**, **Billing Method**, confirma que el tope de gasto
   sigue en `0`.
7. En [`web/remoto.config.js`](../web/remoto.config.js) pon
   `url: "wss://<servidor>:8084/mqtt"` con la dirección del paso 3. Es una dirección
   pública; la contraseña no va en el repositorio.

## Correr el banco virtual en un computador

Para probar o para correrlo solo durante la clase. No tiene costo: usa la cuota
gratuita de EMQX y se apaga con Ctrl+C.

```bash
scripts/correr_banco.sh
```

La primera vez pide la contraseña de `banco1` y la guarda en `~/.labremoto/banco.env`
con permisos `600`; `scripts/correr_banco.sh --cambiar-clave` la vuelve a pedir. La del
banco no se debe parecer a la del curso: quien la adivine puede hacerse pasar por el
banco. También prepara el entorno de Python y compila el simulador con
g++. Los mismos pasos a mano:

```bash
pip install -e ".[remoto]"
g++ -O2 -std=gnu++17 -Ifirmware/lib/labcore/src firmware/src/main_pc.cpp \
    firmware/lib/labcore/src/*.cpp -o banco-pc
export EMQX_USUARIO=banco1
read -s EMQX_CLAVE && export EMQX_CLAVE
python3 scripts/banco_virtual.py --host <servidor> --banco banco1 --programa ./banco-pc
```

Luego abre la página, pestaña *Motor con freno remoto*, entra con tu cuenta, conecta con
la clave del curso, pide el turno, escoge una práctica, envía el experimento y pulsa
INICIO. Las prácticas están en [`web/js/practicas.js`](../web/js/practicas.js), cada una
con la página de la tesis de la que sale. **Descargar CSV** baja la corrida completa.

## Alojar el banco virtual en Google Cloud

Una VM `e2-micro` alcanza: el simulador en tiempo real usa alrededor del 3 % de un
núcleo y unos 2 MB de memoria. La VM y un disco estándar de 10 GB entran en la capa
gratuita si quedan en `us-central1`, `us-west1` o `us-east1`; la IP externa, que la
VM necesita para salir a internet, cuesta USD 0,005 por hora, unos USD 3,65 al mes
con la VM prendida todo el tiempo. Detenida no cobra IP.

1. En la consola de Google Cloud, **Facturación**, **Presupuestos y alertas**, crea un
   presupuesto de USD 5 con alertas al 50, 90 y 100 %. Avisa por correo; no detiene
   nada.
2. **Compute Engine**, **Instancias de VM**, **Crear instancia**: nombre
   `labremoto-banco`, región `us-central1`, serie E2, tipo `e2-micro`, disco de
   arranque Debian 12 estándar de 10 GB. No hace falta abrir puertos en el firewall:
   la VM solo sale hacia EMQX.
3. Entra por **SSH** desde la consola y prepara la VM:

   ```bash
   sudo apt-get update && sudo apt-get install -y git g++ python3-venv
   sudo useradd --system --home /opt/labremoto-control labremoto
   sudo git clone -b main https://github.com/cardel/labremoto-control /opt/labremoto-control
   cd /opt/labremoto-control
   sudo python3 -m venv .venv && sudo .venv/bin/pip install -e ".[remoto]"
   sudo g++ -O2 -std=gnu++17 -Ifirmware/lib/labcore/src firmware/src/main_pc.cpp \
       firmware/lib/labcore/src/*.cpp -o banco-pc
   sudo chown -R labremoto /opt/labremoto-control
   ```
4. Crea `/etc/labremoto/banco.env` con `EMQX_HOST`, `EMQX_USUARIO` y `EMQX_CLAVE`,
   con permisos `600` (`sudo chmod 600 /etc/labremoto/banco.env`).
5. Instala el servicio y arráncalo:

   ```bash
   sudo cp scripts/labremoto-banco.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now labremoto-banco
   journalctl -u labremoto-banco -f   # debe decir "conectado; estado en_linea"
   ```

   Si el simulador se cae, el banco termina con código 1 y systemd lo arranca de
   nuevo a los 30 s.

Si prefieres no pagar la IP, detén la VM fuera de las semanas de laboratorio desde
**Instancias de VM**, **Detener**, y vuelve a iniciarla cuando la necesites: el
servicio arranca solo.
