// Prueba la página con chromium sin pantalla, por el protocolo de
// depuración (CDP) y sin dependencias: abre web/index.html desde el disco,
// activa cada pestaña (la Servo dos veces: con el modelo identificado y con
// el motor y el freno), comprueba que cada una calculó algo, guarda una
// captura en figuras/web_<pestaña>.png y falla si la consola registró un
// error o una excepción.
// Uso: node scripts/probar_web.mjs [--sin-red] [ruta de chromium]
// Con --sin-red el navegador no resuelve ningún nombre: solo se prueba la
// pestaña Filtro, que tiene que seguir calculando con el modelo y avisar que
// CircuitJS no cargó (captura en figuras/web_filtro_sin_red.png).
import { spawn } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync, existsSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const raiz = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const sinRed = process.argv.includes("--sin-red");
const navegador = process.argv.slice(2).find((a) => !a.startsWith("--")) || process.env.CHROMIUM || "chromium";
const perfil = mkdtempSync(path.join(tmpdir(), "labweb-"));
const proc = spawn(navegador, [
  "--headless=new", "--no-sandbox", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
  "--remote-debugging-port=0", `--user-data-dir=${perfil}`, "--window-size=1400,1000",
  ...(sinRed ? ["--host-resolver-rules=MAP * ~NOTFOUND"] : []), "about:blank"
], { stdio: ["ignore", "ignore", "pipe"] });

const esperar = (ms) => new Promise((r) => setTimeout(r, ms));
async function puerto() {
  const f = path.join(perfil, "DevToolsActivePort");
  for (let i = 0; i < 100; i++) {
    if (existsSync(f)) { const l = readFileSync(f, "utf8").split("\n"); if (l[0]) return l[0]; }
    await esperar(100);
  }
  throw new Error("chromium no abrió el puerto de depuración");
}

const p = await puerto();
const objetivos = await (await fetch(`http://127.0.0.1:${p}/json/list`)).json();
const ws = new WebSocket(objetivos.find((o) => o.type === "page").webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener("open", r, { once: true }));
let id = 0;
const pendientes = new Map();
const problemas = [];
ws.addEventListener("message", (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && pendientes.has(m.id)) { pendientes.get(m.id)(m); pendientes.delete(m.id); return; }
  if (m.method === "Runtime.exceptionThrown") problemas.push("excepción: " + JSON.stringify(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text));
  if (m.method === "Runtime.consoleAPICalled" && ["error", "assert"].includes(m.params.type))
    problemas.push("console." + m.params.type + ": " + m.params.args.map((a) => a.value ?? a.description).join(" "));
  if (m.method === "Log.entryAdded" && m.params.entry.level === "error")
    problemas.push("log: " + m.params.entry.text + " " + (m.params.entry.url || ""));
});
function cdp(method, params = {}) {
  return new Promise((r, j) => {
    const n = ++id;
    pendientes.set(n, (m) => (m.error ? j(new Error(method + ": " + m.error.message)) : r(m.result)));
    ws.send(JSON.stringify({ id: n, method, params }));
  });
}
async function evaluar(expr) {
  const r = await cdp("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
  return r.result.value;
}

await cdp("Runtime.enable");
await cdp("Log.enable");
await cdp("Page.enable");
await cdp("Emulation.setDeviceMetricsOverride", { width: 1400, height: 1000, deviceScaleFactor: 1, mobile: false });
const url = pathToFileURL(path.join(raiz, "web", "index.html")).href;

const PESTANAS = [
  { nombre: "servo", espera: 1500, comprobar: `({sobrepaso: document.getElementById("s-m-sobrepaso").textContent,
      error: document.getElementById("s-m-error").textContent, mf: document.getElementById("s-m-mf").textContent,
      calculo: document.getElementById("s-m-ms").textContent})`,
    ok: (r) => r.sobrepaso.endsWith("%") && r.error !== "" },
  { nombre: "servo+motor+freno", archivo: "servo_motor", espera: 1500,
    comprobar: `({planta: document.getElementById("s-planta").value,
      freno: document.getElementById("s-freno").checked, imax: document.getElementById("s-m-imax").textContent,
      error: document.getElementById("s-m-error").textContent, pulsos: document.getElementById("s-pulsos-v").textContent,
      retardo_ms: document.getElementById("s-retardo-ms").textContent})`,
    ok: (r) => r.planta === "motor" && r.freno && r.imax.endsWith(" A") && r.pulsos === "1024" },
  { nombre: "filtro", espera: 12000, comprobar: `({bode: document.getElementById("f-m-bode").textContent,
      sim: document.getElementById("f-m-sim").textContent, aviso: document.getElementById("f-cj-aviso").textContent,
      iframe: document.getElementById("f-circuitjs").src.slice(0, 60),
      lazo_sobrepaso: document.getElementById("f-l-sobrepaso").textContent,
      lazo_error: document.getElementById("f-l-error").textContent,
      lazo_mf: document.getElementById("f-l-mf").textContent})`,
    ok: (r) => Math.abs(Number(r.bode) - Number(r.sim)) < 0.02 && r.lazo_sobrepaso.endsWith("%") &&
      Math.abs(Number(r.lazo_error)) < 0.01 && r.lazo_mf.includes("grados") },
  { nombre: "micro", espera: 8000, comprobar: `({serie: document.getElementById("m-serie").textContent.split("\\n").slice(-3),
      tsim: document.getElementById("m-tsim").textContent, factor: document.getElementById("m-factor").textContent,
      pwm: document.getElementById("m-pwm").textContent, modelo: document.getElementById("m-modelo").value,
      corriente: document.getElementById("m-corriente").textContent})`,
    ok: (r) => r.serie.some((l) => l.startsWith("M ")) && parseFloat(r.tsim) > 2 && r.modelo === "motor" &&
      r.corriente.endsWith(" A") }
];

// La ruta del informe es relativa a la raíz, para que no dependa de la máquina.
const informe = { url: path.relative(raiz, path.join(raiz, "web", "index.html")), sin_red: sinRed, pestanas: {}, problemas };
let fallo = false;
if (sinRed) {
  PESTANAS.splice(0, PESTANAS.length, {
    nombre: "filtro", archivo: "filtro_sin_red", espera: 4000,
    comprobar: PESTANAS[2].comprobar.replace("})", ", visible: document.getElementById('f-circuitjs').style.display})"),
    ok: (r) => Math.abs(Number(r.bode) - Number(r.sim)) < 0.02 && r.aviso.includes("no cargó") && r.visible === "none" &&
      r.lazo_sobrepaso.endsWith("%")
  });
}
for (const t of PESTANAS) {
  await cdp("Page.navigate", { url: url + "#" + t.nombre });
  for (let i = 0; i < 100 && !(await evaluar("document.body && document.body.getAttribute('data-listo')")); i++) await esperar(100);
  await cdp("Page.reload", { ignoreCache: true });
  for (let i = 0; i < 100 && !(await evaluar("document.body && document.body.getAttribute('data-listo')")); i++) await esperar(100);
  await esperar(t.espera);
  const r = await evaluar(t.comprobar);
  const bien = t.ok(r);
  fallo ||= !bien;
  informe.pestanas[t.nombre] = { ...r, ok: bien };
  const alto = await evaluar("document.documentElement.scrollHeight");
  const cap = await cdp("Page.captureScreenshot", {
    format: "png", captureBeyondViewport: true, clip: { x: 0, y: 0, width: 1400, height: alto, scale: 1 }
  });
  writeFileSync(path.join(raiz, "figuras", `web_${t.archivo || t.nombre}.png`), Buffer.from(cap.data, "base64"));
}
ws.close();
proc.kill();
rmSync(perfil, { recursive: true, force: true });
// Sin red, el error de red del sondeo a falstad.com es el esperado y no cuenta.
if (sinRed) informe.problemas = problemas.filter((x) => !x.includes("falstad.com") && !x.includes("ERR_NAME"));
fallo ||= informe.problemas.length > 0;
informe.resultado = fallo ? "FALLA" : "PASA";
writeFileSync(path.join(raiz, "figuras", sinRed ? "prueba_web_sin_red.json" : "prueba_web.json"),
  JSON.stringify(informe, null, 2) + "\n");
console.log(JSON.stringify(informe, null, 2));
process.exit(fallo ? 1 : 0);
