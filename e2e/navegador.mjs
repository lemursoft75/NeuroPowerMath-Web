// Prueba de punta a punta en Chromium: carga la app, calcula en cada tipo de
// herramienta y falla si hay errores en la consola.
//
//   node e2e/navegador.mjs                    -> usa la CDN real (CI)
//   CDN_LOCAL=/ruta node e2e/navegador.mjs    -> sirve las bibliotecas desde copias locales
//   CAPTURAS=/ruta  -> guarda capturas de pantalla
import { createServer } from "node:http";
import { readFile, stat } from "node:fs/promises";
import { createRequire } from "node:module";
import { extname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const RAIZ = resolve(fileURLToPath(new URL("..", import.meta.url)));
const TIPOS = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
  ".py": "text/plain", ".json": "application/json", ".png": "image/png", ".jpg": "image/jpeg",
  ".wasm": "application/wasm", ".zip": "application/zip", ".whl": "application/zip", ".woff2": "font/woff2", ".mp3": "audio/mpeg", ".mp4": "video/mp4", ".webm": "video/webm", ".ttf": "font/ttf", ".woff": "font/woff" };

const servidor = createServer(async (req, res) => {
  const ruta = join(RAIZ, decodeURIComponent(new URL(req.url, "http://x").pathname));
  try {
    const archivo = (await stat(ruta)).isDirectory() ? join(ruta, "index.html") : ruta;
    res.writeHead(200, { "content-type": TIPOS[extname(archivo)] || "application/octet-stream" });
    res.end(await readFile(archivo));
  } catch {
    res.writeHead(404).end("no encontrado");
  }
}).listen(0);
const BASE = `http://127.0.0.1:${servidor.address().port}/`;

const navegador = await chromium.launch();
const contexto = await navegador.newContext({ viewport: { width: 1280, height: 900 } });
// La cinemática de bienvenida tiene su propia prueba; en las demás se omite
await contexto.addInitScript(() => { localStorage.setItem("npm-intro", "no"); localStorage.setItem("npm-musica", "no");
  localStorage.setItem("npm-festejo", "no"); });

if (process.env.CDN_LOCAL) {
  const local = process.env.CDN_LOCAL;
  await contexto.route("https://cdn.jsdelivr.net/**", async (ruta) => {
    const url = new URL(ruta.request().url());
    let archivo = null;
    let m;
    if ((m = url.pathname.match(/^\/pyodide\/v[^/]+\/full\/(.+)$/))) {
      archivo = m[1].endsWith(".whl") ? join(local, "wheels", m[1]) : join(local, "pyodide", m[1]);
    } else if ((m = url.pathname.match(/^\/npm\/katex@[^/]+\/dist\/(.+)$/))) {
      archivo = join(local, "katex", m[1]);
    } else if ((m = url.pathname.match(/^\/npm\/@fontsource\/([^@]+)@[^/]+\/(.+)$/))) {
      archivo = join(local, "fontsource", m[1], m[2]);
    } else if (url.pathname.includes("plotly")) {
      archivo = join(local, "plotly.min.js");
    }
    if (!archivo) return ruta.abort();
    try {
      await ruta.fulfill({ body: await readFile(archivo), contentType: TIPOS[extname(archivo)] || "application/octet-stream",
        headers: { "access-control-allow-origin": "*" } });
    } catch {
      await ruta.fulfill({ status: 404, body: "", headers: { "access-control-allow-origin": "*" } });
    }
  });
}

const pagina = await contexto.newPage();
const errores = [];
pagina.on("console", (m) => { if (m.type() === "error") errores.push(m.text()); });
pagina.on("pageerror", (e) => errores.push(String(e)));

let fallos = 0;
async function prueba(nombre, fn) {
  const inicio = Date.now();
  try {
    await fn();
    console.log(`✓ ${nombre} (${((Date.now() - inicio) / 1000).toFixed(1)} s)`);
  } catch (e) {
    fallos += 1;
    console.log(`✗ ${nombre}\n   ${String(e.message).split("\n").slice(0, 4).join("\n   ")}`);
  }
}

async function captura(nombre) {
  if (process.env.CAPTURAS) await pagina.screenshot({ path: join(process.env.CAPTURAS, `${nombre}.png`), fullPage: true });
}

async function calcularCon(herramienta, valores) {
  await pagina.goto(`${BASE}#/${herramienta}`);
  await pagina.locator("#boton-calcular:not([disabled])").waitFor({ timeout: 15000 });
  for (const [campo, valor] of Object.entries(valores)) {
    const el = pagina.locator(`#campo-${campo}`);
    if (await el.evaluate((e) => e.tagName === "SELECT")) await el.selectOption(valor);
    else await el.fill(valor);
  }
  await pagina.click("#boton-calcular");
  await pagina.locator("#resultado .resultado, #resultado .aviso-error").first().waitFor({ timeout: 60000 });
  return (await pagina.locator("#resultado").innerText());
}

function espera(cond, mensaje) {
  if (!cond) throw new Error(mensaje);
}

await prueba("carga el motor de Python", async () => {
  await pagina.goto(BASE);
  await pagina.locator('#estado-motor[data-estado="listo"]').waitFor({ timeout: 240000 });
  await pagina.locator('#menu a[data-id="mod-viga"]').waitFor({ timeout: 10000 });
});

await prueba("vista previa en vivo con KaTeX", async () => {
  await pagina.goto(`${BASE}#/integrar`);
  await pagina.fill("#campo-expr", "3x^2 + sen(x)/√x");
  await pagina.locator(".vista-previa .katex").waitFor({ timeout: 10000 });
  await pagina.fill("#campo-expr", "__import__('os')");
  await pagina.locator(".vista-previa.error").waitFor({ timeout: 10000 });
});

await prueba("teclado xⁿ sin base y error explicado", async () => {
  await pagina.goto(`${BASE}#/integrar`);
  await pagina.fill("#campo-expr", "1/");
  await pagina.locator("#campo-expr").focus();
  await pagina.locator(".teclado button", { hasText: "xⁿ" }).click();
  const valor = await pagina.inputValue("#campo-expr");
  espera(valor === "1/x^()", `el teclado insertó '${valor}'`);
  await pagina.fill("#campo-expr", "1/^(5)+1");
  const aviso = pagina.locator(".vista-previa.error", { hasText: "Falta la base" });
  await aviso.waitFor({ timeout: 10000 });
  const texto = await aviso.innerText();
  espera(texto.includes("Falta la base de la potencia") && !texto.includes("syntax"), `mensaje: ${texto}`);
});

await prueba("integral por sustitución verificada", async () => {
  const t = await calcularCon("integrar", { expr: "4x^2/(1 - 8x^3)^4" });
  espera(t.includes("Verificado"), "falta la verificación");
  espera(t.includes("Sustitución"), "falta la técnica");
  espera(await pagina.locator("#resultado .katex").count() > 2, "no se renderizó LaTeX");
  await captura("integral");
});

await prueba("resultado largo se parte en varias líneas (pantalla e impresión)", async () => {
  await pagina.setViewportSize({ width: 390, height: 844 });
  await calcularCon("integrar", { expr: "1/(x^5+1)" });
  const desborda = () => pagina.locator("#resultado .ecuacion").first().evaluate((e) => {
    const k = e.querySelector(".katex");
    return { ancho: e.clientWidth, contenido: e.scrollWidth, alto: k.getBoundingClientRect().height };
  });
  await captura("resultado-largo-movil");
  // En un celular cada término va en su propia línea (alguno muy largo puede
  // desplazarse de lado); en una hoja carta/A4 no debe salirse nada.
  const pantalla = await desborda();
  espera(pantalla.alto > 150, `no se partió en líneas: ${JSON.stringify(pantalla)}`);
  await pagina.setViewportSize({ width: 720, height: 1000 });
  await pagina.emulateMedia({ media: "print" });
  await captura("resultado-largo-impresion");
  const hoja = await desborda();
  espera(hoja.contenido <= hoja.ancho + 2, `se sale al imprimir: ${JSON.stringify(hoja)}`);
  if (process.env.CAPTURAS) await pagina.pdf({ path: join(process.env.CAPTURAS, "resultado-largo.pdf"), format: "Letter" });
  await pagina.emulateMedia({ media: "screen" });
  await pagina.setViewportSize({ width: 1280, height: 900 });
});

await prueba("integral impropia divergente", async () => {
  const t = await calcularCon("definida", { expr: "1/x", a: "-1", b: "1" });
  espera(t.includes("DIVERGE"), "no avisó la divergencia");
  await pagina.locator("#resultado .grafica .main-svg").first().waitFor({ timeout: 30000 });
});

await prueba("ecuación diferencial con condiciones iniciales y gráfica", async () => {
  const t = await calcularCon("edo", { expr: "y'' + 4y = 0", condiciones: "y(0)=1, y'(0)=0" });
  espera(t.includes("checkodesol"), "no se verificó");
  await pagina.locator("#resultado .grafica .main-svg").first().waitFor({ timeout: 30000 });
  await captura("edo");
});

await prueba("integral doble con gráfica 3D", async () => {
  const t = await calcularCon("doble", { expr: "x y", orden: "dydx", x_a: "0", x_b: "1", y_a: "0", y_b: "x" });
  espera(t.includes("Fubini"), "faltan los pasos");
  await pagina.locator("#resultado .grafica .gl-container").first().waitFor({ state: "attached", timeout: 30000 });
});

await prueba("sólido de revolución", async () => {
  const t = await calcularCon("solido", { expr: "√x", a: "0", b: "4" });
  espera(t.includes("discos"), "falta el método");
  await captura("solido");
});

await prueba("sistema de ecuaciones", async () => {
  const t = await calcularCon("sistema", { expr: "x + y + z = 6; x - y = 0; 2z = 4" });
  espera(t.includes("Cramer"), "falta Cramer");
});

await prueba("módulo de ingeniería: viga", async () => {
  const t = await calcularCon("mod-viga", { longitud: "4", puntuales: "10@2", distribuidas: "" });
  espera(/Reacción en A[^\n]*\n?\s*5/.test(t), `reacción incorrecta: ${t.slice(0, 200)}`);
  await captura("viga");
});

await prueba("enlace compartido calcula automáticamente", async () => {
  await pagina.goto(`${BASE}#/limite?expr=sin(x)%2Fx&punto=0`);
  await pagina.reload();
  await pagina.locator("#resultado .resultado").waitFor({ timeout: 240000 });
  espera((await pagina.locator("#resultado").innerText()).includes("Límite"), "no calculó el límite");
});

await prueba("cancelar un cálculo reinicia el motor", async () => {
  await pagina.goto(`${BASE}#/integrar`);
  await pagina.locator("#boton-calcular:not([disabled])").waitFor({ timeout: 15000 });
  await pagina.fill("#campo-expr", "x^20 e^(x^3) sen(x)^9 / (1 + x^4 + x^7)");
  await pagina.click("#boton-calcular");
  await pagina.locator(".calculando").waitFor({ timeout: 5000 });
  await pagina.keyboard.press("Escape");
  await pagina.locator("#resultado .aviso-error").waitFor({ timeout: 5000 });
  espera((await pagina.locator("#resultado").innerText()).includes("cancelado"), "no informó la cancelación");
  await pagina.locator('#estado-motor[data-estado="listo"]').waitFor({ timeout: 240000 });
});

await prueba("historial", async () => {
  await pagina.goto(`${BASE}#/historial`);
  espera(await pagina.locator(".historial li").count() >= 3, "el historial no guardó cálculos");
});

await prueba("vista móvil y tema oscuro", async () => {
  await pagina.setViewportSize({ width: 390, height: 844 });
  await pagina.emulateMedia({ colorScheme: "dark" });
  await calcularCon("derivar", { expr: "x^2 sen(x)" });
  // El botón de menú debe ser el elemento que recibe el toque en su posición
  const arriba = await pagina.evaluate(() => {
    const r = document.querySelector("#boton-menu").getBoundingClientRect();
    const el = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    return el?.closest("#boton-menu") ? "boton-menu" : `${el?.tagName}#${el?.id}.${el?.className}`;
  });
  espera(arriba === "boton-menu", `el botón de menú está tapado por ${arriba}`);
  // force: ya se comprobó arriba que el botón es el elemento visible en esa posición;
  // evita la espera de "estabilidad" de Playwright, que a veces no termina en Chromium headless.
  await pagina.click("#boton-menu", { force: true });
  await pagina.locator("#menu").evaluate((m) => new Promise((ok) => setTimeout(ok, 300)));
  espera(await pagina.evaluate(() => document.body.classList.contains("menu-abierto")), "el menú no se abrió");
  const solape = await pagina.evaluate(() =>
    document.querySelector("#menu").getBoundingClientRect().top - document.querySelector(".barra").getBoundingClientRect().bottom);
  espera(solape >= -1, `el menú tapa la barra superior (${solape}px)`);
  await captura("movil-menu");
  await pagina.click("#boton-menu", { force: true });
  await pagina.waitForTimeout(300);
  espera(!(await pagina.evaluate(() => document.body.classList.contains("menu-abierto"))), "el menú no se cerró");
  await captura("movil-derivada");
  await pagina.setViewportSize({ width: 1280, height: 900 });
  await pagina.emulateMedia({ colorScheme: "light" });
});

const relevantes = errores.filter((e) => !/favicon|ERR_ABORTED/.test(e));
await prueba("cinemática de bienvenida: aparece, se puede saltar y no se repite", async () => {
  const ctx = await navegador.newContext({ viewport: { width: 390, height: 844 } });
  if (process.env.CDN_LOCAL) await ctx.route("https://cdn.jsdelivr.net/**", (r) => r.abort());
  const p = await ctx.newPage();
  await p.goto(BASE);
  const capa = p.locator("#intro");
  const musica = p.locator("#boton-musica");
  await capa.waitFor({ timeout: 5000 });
  // Portada «Iniciar»: su toque desbloquea el sonido (la música queda activada por defecto)
  await p.locator(".intro-iniciar").click();
  const tipo = await p.locator("#intro video source").getAttribute("type");
  espera(tipo === "video/mp4", "falta el video");
  // El Chromium de Playwright no trae H.264: si el video no se puede reproducir
  // la capa debe cerrarse sola; si se puede, se salta con el botón.
  if (await capa.count()) await p.locator(".intro-saltar").click({ timeout: 2000 }).catch(() => {});
  await capa.waitFor({ state: "detached", timeout: 5000 });
  // Música activada por defecto: suena sin más toques gracias a «Iniciar»
  const sonando = () => p.waitForFunction(() => document.querySelector("#boton-musica").classList.contains("sonando"),
    null, { timeout: 5000 });
  espera(await musica.getAttribute("aria-pressed") === "true", "la música no está activada por defecto");
  await sonando();
  // Al recargar en la misma sesión no hay portada; la música sigue con el primer toque
  await p.reload();
  await p.waitForTimeout(500);
  espera(await capa.count() === 0, "se volvió a mostrar en la misma sesión");
  await p.locator("main").click();
  await sonando();
  // Se silencia con el botón y se recuerda
  await musica.click();
  espera(await musica.getAttribute("aria-pressed") === "false", "no se pudo silenciar");
  espera(!(await musica.evaluate((x) => x.classList.contains("sonando"))), "sigue sonando");
  await p.reload();
  espera(await musica.getAttribute("aria-pressed") === "false", "no recordó que se silenció");
  await ctx.close();
});

await prueba("festejo al tener resultado y botón Salir", async () => {
  await pagina.evaluate(() => localStorage.removeItem("npm-festejo"));
  await pagina.setViewportSize({ width: 390, height: 844 });
  // Un ejemplo solo llena el campo: no calcula ni festeja hasta pulsar «Calcular»
  await pagina.goto(`${BASE}#/derivar`);
  await pagina.locator("#boton-calcular:not([disabled])").waitFor({ timeout: 15000 });
  const chip = pagina.locator(".ejemplos .chip").first();
  await chip.click();
  await pagina.waitForTimeout(1200);
  espera(await pagina.inputValue("#campo-expr") === (await chip.innerText()).trim(), "el ejemplo no llenó el campo");
  espera(await pagina.locator("#resultado .resultado").count() === 0, "el ejemplo se calculó sin pulsar Calcular");
  espera(await pagina.locator("#festejo.visible").count() === 0, "salió el festejo sin pulsar Calcular");
  await pagina.click("#boton-calcular");
  await pagina.locator("#resultado .resultado").waitFor({ timeout: 60000 });
  const caja = pagina.locator("#festejo.visible");
  await caja.waitFor({ timeout: 5000 });
  const r = await caja.boundingBox();
  espera(r.x + r.width > 360 && r.y < 160, `el recuadro no está arriba a la derecha: ${JSON.stringify(r)}`);
  espera(r.width >= 200, `el recuadro es muy pequeño: ${r.width}px`);
  await captura("festejo-movil");
  await pagina.locator(".festejo-cerrar").click();
  await pagina.locator("#festejo.visible").waitFor({ state: "detached", timeout: 3000 });
  // «Limpiar» también quita el recuadro
  await pagina.click("#boton-calcular");
  await caja.waitFor({ timeout: 60000 });
  await pagina.locator("button", { hasText: "Limpiar" }).click();
  await pagina.locator("#festejo.visible").waitFor({ state: "detached", timeout: 3000 });
  await pagina.evaluate(() => localStorage.setItem("npm-festejo", "no"));
  // Salir: pantalla de despedida y volver a entrar
  await pagina.click("#boton-menu", { force: true });
  await pagina.locator(".menu-salir").click();
  await pagina.locator("#salida").waitFor({ timeout: 3000 });
  await pagina.waitForTimeout(500);
  await captura("salida-movil");
  await pagina.locator("#salida button").click();
  await pagina.waitForLoadState("load");
  await pagina.locator('#estado-motor[data-estado="listo"]').waitFor({ timeout: 240000 });
  espera(await pagina.locator("#salida").count() === 0, "la pantalla de salida no se cerró");
  await pagina.setViewportSize({ width: 1280, height: 900 });
});

await prueba("la app (motor y gráficas incluidos) funciona aunque la CDN externa no responda", async () => {
  const ctx = await navegador.newContext({ viewport: { width: 390, height: 844 } });
  await ctx.addInitScript(() => { localStorage.setItem("npm-intro", "no"); localStorage.setItem("npm-musica", "no"); });
  await ctx.route("https://cdn.jsdelivr.net/**", () => {});   // nunca responde
  const p = await ctx.newPage();
  await p.goto(BASE, { waitUntil: "commit" });
  await p.locator(".barra .marca").waitFor({ state: "visible", timeout: 5000 });
  await p.locator("#campo-expr").waitFor({ state: "visible", timeout: 5000 });
  const fondo = await p.evaluate(() => getComputedStyle(document.body).backgroundColor);
  espera(fondo !== "rgba(0, 0, 0, 0)" && fondo !== "rgb(255, 255, 255)", `la página se ve en blanco (${fondo})`);
  // Python, SymPy y Plotly se sirven desde el propio sitio: el motor debe quedar listo
  await p.locator('#estado-motor[data-estado="listo"]').waitFor({ timeout: 120000 });
  await p.goto(`${BASE}#/graficar`);
  await p.locator("#boton-calcular:not([disabled])").waitFor({ timeout: 15000 });
  await p.fill("#campo-expr", "sen(x)");
  await p.click("#boton-calcular");
  await p.locator("#resultado .grafica .main-svg").first().waitFor({ timeout: 30000 });
  await ctx.close();
});

await prueba("calculadora numérica con su teclado", async () => {
  await pagina.goto(`${BASE}#/calculadora`);
  await pagina.locator("#boton-calcular:not([disabled])").waitFor({ timeout: 15000 });
  const tecla = (t) => pagina.locator(".teclado-calculadora button", { hasText: new RegExp(`^${t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}$`) }).click();
  for (const t of ["1", "2", "+", "3", "×", "4"]) await tecla(t);
  espera((await pagina.inputValue("#campo-expr")).replace(/\s/g, "") === "12+3×4", `las teclas no escriben la operación: «${await pagina.inputValue("#campo-expr")}»`);
  await tecla("=");
  await pagina.locator("#resultado .resultado").first().waitFor({ timeout: 30000 });
  espera((await pagina.locator("#resultado").innerText()).includes("24"), "12 + 3 × 4 debe dar 24");
  await tecla("⌫");
  espera((await pagina.inputValue("#campo-expr")).replace(/\s/g, "") === "12+3×", "⌫ debe borrar el último carácter");
  await tecla("C");
  espera((await pagina.inputValue("#campo-expr")) === "", "C debe borrar todo");
  for (const t of ["1", "÷", "3"]) await tecla(t);
  await tecla("=");
  await pagina.locator("#resultado .resultado").first().waitFor({ timeout: 30000 });
  espera((await pagina.locator("#resultado").innerText()).includes("0.33333"), "1 ÷ 3 debe mostrar el decimal");
  // Secante con ángulo en grados: sec(60°) = 2
  await tecla("C");
  for (const t of ["sec", "6", "0", "°"]) await tecla(t);
  espera((await pagina.inputValue("#campo-expr")) === "sec(60°)", `sec no escribe bien: «${await pagina.inputValue("#campo-expr")}»`);
  await tecla("=");
  await pagina.locator("#resultado .resultado").first().waitFor({ timeout: 30000 });
  espera((await pagina.locator("#resultado .katex").first().innerText()).includes("2"), "sec(60°) debe dar 2");
  for (const t of ["csc", "cot", "sen⁻¹", "cos⁻¹", "tan⁻¹", "ⁿ√"]) {
    espera(await pagina.locator(".teclado-calculadora button", { hasText: t }).count(), `falta la tecla ${t}`);
  }
});

await prueba("la calculadora no adelanta el resultado antes de Calcular", async () => {
  await pagina.goto(`${BASE}#/calculadora`);
  await pagina.locator("#boton-calcular:not([disabled])").waitFor({ timeout: 15000 });
  await pagina.fill("#campo-expr", "√8 + 1/3 + 1/6");
  await pagina.waitForTimeout(1200);
  const vista = pagina.locator(".vista-previa").first();
  espera((await vista.innerText()).trim() === "", `la vista previa muestra «${await vista.innerText()}» antes de calcular`);
  espera((await pagina.locator("#resultado").innerText()).trim() === "", "no debe haber resultado antes de Calcular");
  await pagina.fill("#campo-expr", "3 +");
  await pagina.locator(".vista-previa.error").first().waitFor({ timeout: 10000 });
});

await prueba("al calcular, la pantalla baja hasta el resultado sin taparlo con Joch", async () => {
  const ctx = await navegador.newContext({ viewport: { width: 390, height: 700 }, hasTouch: true, isMobile: true });
  await ctx.addInitScript(() => { localStorage.setItem("npm-intro", "no"); localStorage.setItem("npm-musica", "no"); });
  const p = await ctx.newPage();
  await p.goto(`${BASE}#/integrar`);
  await p.locator("#boton-calcular:not([disabled])").waitFor({ timeout: 240000 });
  await p.fill("#campo-expr", "x cos(x)");
  await p.click("#boton-calcular");
  await p.locator("#resultado .resultado").first().waitFor({ timeout: 60000 });
  await p.locator("#festejo.visible").waitFor({ timeout: 10000 });
  await p.waitForTimeout(1500);
  const r = await p.evaluate(() => ({
    scroll: scrollY,
    resultado: document.querySelector("#resultado").getBoundingClientRect().top,
    caja: document.querySelector("#festejo").getBoundingClientRect().bottom,
    alto: innerHeight,
  }));
  espera(r.scroll > 100, `la página no bajó (scrollY = ${r.scroll})`);
  espera(r.resultado >= r.caja - 1, `el recuadro de Joch tapa el inicio del resultado (${r.resultado} < ${r.caja})`);
  espera(r.resultado < r.alto * 0.6, `el resultado quedó muy abajo (${r.resultado} de ${r.alto})`);
  await ctx.close();
});

await prueba("Imprimir / PDF abre la impresión en el mismo toque (requisito de Safari en iPhone)", async () => {
  await pagina.goto(`${BASE}#/graficar`);
  await pagina.locator("#boton-calcular:not([disabled])").waitFor({ timeout: 15000 });
  await pagina.fill("#campo-expr", "sen(x)");
  await pagina.click("#boton-calcular");
  await pagina.locator("#resultado .grafica .main-svg").first().waitFor({ timeout: 30000 });
  await pagina.evaluate(() => {
    // Safari solo permite imprimir durante el toque: window.event es el clic mientras se atiende
    // y deja de serlo después de cualquier espera (await)
    window.print = () => {
      window.__impresion = { enClic: window.event?.type === "click",
        fondo: document.querySelector("#resultado .grafica .main-svg").style.background };
      window.dispatchEvent(new Event("beforeprint"));
    };
  });
  await pagina.click("#resultado button:has-text('Imprimir')");
  const r = await pagina.evaluate(() => window.__impresion);
  espera(r, "no se llamó a window.print()");
  espera(r.enClic, "window.print() se llamó después de una espera: Safari en iPhone lo bloquea");
  espera(r.fondo === "rgb(255, 255, 255)", `la gráfica no se repintó para imprimir (${r.fondo})`);
  await pagina.evaluate(() => window.dispatchEvent(new Event("afterprint")));
});

await prueba("los ejemplos de Graficar funciones no marcan error", async () => {
  await pagina.goto(`${BASE}#/graficar`);
  await pagina.locator("#boton-calcular:not([disabled])").waitFor({ timeout: 15000 });
  for (const chip of await pagina.locator(".ejemplos .chip").all()) {
    await chip.click();
    await pagina.waitForTimeout(900);
    const vista = pagina.locator(".vista-previa").first();
    espera(!(await vista.evaluate((e) => e.classList.contains("error"))),
      `la vista previa marca error con «${await chip.innerText()}»: ${await vista.innerText()}`);
  }
  await pagina.click("#boton-calcular");
  await pagina.locator("#resultado .grafica .main-svg").first().waitFor({ timeout: 30000 });
});

await prueba("sin errores en la consola", async () => {
  espera(relevantes.length === 0, relevantes.join("\n"));
});

await navegador.close();
servidor.close();
console.log(fallos ? `\n${fallos} prueba(s) fallaron` : "\nTodas las pruebas de navegador pasaron");
process.exit(fallos ? 1 : 0);
