// Interfaz de Neuro Power Math.
import { GRUPOS, HERRAMIENTAS, TECLADO, TECLADO_CALCULADORA } from "./herramientas.js?v=1.5.4";
import { Motor } from "./motor.js?v=1.5.4";
import { dibujar, limpiar as limpiarGrafica, repintarGraficas } from "./graficas.js?v=1.5.4";
import { iniciarMusica } from "./musica.js?v=1.5.4";
import { festejar, ocultarFestejo, salir } from "./extras.js?v=1.5.4";

const $ = (selector, raiz = document) => raiz.querySelector(selector);
const crear = (etiqueta, atributos = {}, ...hijos) => {
  const el = document.createElement(etiqueta);
  for (const [k, v] of Object.entries(atributos)) {
    if (v == null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "texto") el.textContent = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const h of hijos.flat()) if (h != null) el.append(h);
  return el;
};

const estado = { herramienta: null, modulos: [], ultimo: null, campoActivo: null };
const CLAVE_HISTORIAL = "npm-historial-v1";

// ---------------------------------------------------------------------------
// Motor de cálculo
// ---------------------------------------------------------------------------

const indicador = $("#estado-motor");
const motor = new Motor({
  alProgreso: (texto) => mostrarEstado("cargando", texto),
  alListo: async () => {
    mostrarEstado("listo", "Motor listo");
    const r = await motor.ejecutar("modulos", {});
    if (r.ok) {
      estado.modulos = r.modulos;
      construirMenu();
    }
    actualizarBotones();
    refrescarVistasPrevias();
    // Si se abrió un enlace compartido con datos, se calcula en cuanto hay motor.
    const { valores } = leerRuta();
    if (estado.herramienta && Object.keys(valores).length) calcular();
  },
  alFallo: (texto) => mostrarEstado("error", `No se pudo cargar el motor: ${texto}. Revisa tu conexión y recarga la página.`),
});

function mostrarEstado(tipo, texto) {
  indicador.dataset.estado = tipo;
  $(".estado-texto", indicador).textContent = texto;
  actualizarBotones();
}

// ---------------------------------------------------------------------------
// LaTeX
// ---------------------------------------------------------------------------

// KaTeX solo parte una fórmula en varias líneas en modo "en línea" (tras + − = del
// nivel superior). Para que los resultados largos no se salgan de la pantalla ni
// de la hoja impresa, se renderizan en ese modo pero con el tamaño del modo
// "display": \frac, \int, \sum y \lim del nivel superior se pasan a su forma grande.
function comoBloqueDivisible(codigo) {
  let salida = "", nivel = 0, entornos = 0;
  for (let i = 0; i < codigo.length; i++) {
    const c = codigo[i];
    if (c === "\\") {
      const m = /^\\([a-zA-Z]+|.)/.exec(codigo.slice(i));
      const cmd = m[1];
      if (cmd === "begin") entornos++;
      if (cmd === "end") entornos--;
      const arriba = nivel === 0 && entornos === 0;  // dentro de \begin{…} se deja igual
      if (arriba && cmd === "frac") salida += "\\dfrac";
      else if (arriba && /^(int|iint|iiint|oint)$/.test(cmd)) salida += `{\\displaystyle\\${cmd}}`;
      else if (arriba && /^(sum|prod|lim)$/.test(cmd)) salida += `\\${cmd}\\limits`;
      else salida += m[0];
      i += m[0].length - 1;
      continue;
    }
    if (c === "{") nivel++;
    else if (c === "}") nivel--;
    salida += c;
  }
  return salida;
}

function latex(destino, codigo, display = true) {
  destino.classList.add("math");
  if (display) destino.classList.add("math-bloque");
  if (window.katex) {
    const fuente = display ? comoBloqueDivisible(codigo) : codigo;
    window.katex.render(fuente, destino, { displayMode: false, throwOnError: false, strict: false });
  } else {
    destino.textContent = codigo;
  }
  return destino;
}

// ---------------------------------------------------------------------------
// Menú y navegación
// ---------------------------------------------------------------------------

function todasLasHerramientas() {
  const modulos = estado.modulos.map((m) => ({
    id: `mod-${m.id}`, grupo: `ing-${m.categoria}`, titulo: m.titulo, op: "modulo", modulo: m.id,
    descripcion: "", campos: m.campos.map((c) => ({ ...c, tipo: c.tipo === "opciones" ? "opciones" : "texto",
      placeholder: c.ejemplo })),
    ejemplos: [Object.fromEntries(m.campos.map((c) => [c.id, c.valor || c.ejemplo]))],
  }));
  return [...HERRAMIENTAS, ...modulos];
}

function construirMenu() {
  const nav = $("#menu");
  nav.replaceChildren();
  const grupos = [...GRUPOS];
  for (const cat of [...new Set(estado.modulos.map((m) => m.categoria))]) {
    grupos.push({ id: `ing-${cat}`, titulo: `Ingeniería · ${cat}`.replace("Ingeniería · Economía", "Economía") });
  }
  const herramientas = todasLasHerramientas();
  for (const g of grupos) {
    const lista = crear("ul");
    for (const h of herramientas.filter((x) => x.grupo === g.id)) {
      lista.append(crear("li", {}, crear("a", { href: `#/${h.id}`, "data-id": h.id, texto: h.titulo })));
    }
    nav.append(crear("details", { open: true }, crear("summary", { texto: g.titulo }), lista));
  }
  if (!estado.modulos.length) {
    nav.append(crear("p", { class: "menu-nota", texto: "Los módulos de ingeniería aparecerán al cargar el motor…" }));
  }
  nav.append(crear("details", { open: true }, crear("summary", { texto: "Más" }), crear("ul", {},
    crear("li", {}, crear("a", { href: "#/historial", "data-id": "historial", texto: "Historial" })),
    crear("li", {}, crear("a", { href: "#/ayuda", "data-id": "ayuda", texto: "Ayuda y sintaxis" })))));
  // En el celular «Salir» va aquí (en la barra no cabe); en escritorio está en la barra
  nav.append(crear("button", { type: "button", class: "menu-salir", texto: "⏻  Salir", onclick: salir }));
  marcarActivo();
}

function marcarActivo() {
  const id = estado.herramienta?.id || leerRuta().id;
  for (const a of document.querySelectorAll("#menu a")) {
    a.toggleAttribute("aria-current", a.dataset.id === id);
  }
}

function leerRuta() {
  const [ruta, consulta = ""] = location.hash.replace(/^#\/?/, "").split("?");
  return { id: ruta || "calculadora", valores: Object.fromEntries(new URLSearchParams(consulta)) };
}

function navegar() {
  const { id, valores } = leerRuta();
  document.body.classList.remove("menu-abierto");
  if (id === "ayuda") return mostrarAyuda();
  if (id === "historial") return mostrarHistorial();
  const h = todasLasHerramientas().find((x) => x.id === id);
  if (!h) {
    if (id.startsWith("mod-") && !estado.modulos.length) {
      // Aún no cargan los módulos: se reintenta al terminar.
      estado.herramienta = null;
      $("#contenido").replaceChildren(crear("p", { class: "cargando", texto: "Cargando módulos de ingeniería…" }));
      const reintentar = setInterval(() => {
        if (estado.modulos.length) { clearInterval(reintentar); navegar(); }
      }, 300);
      return;
    }
    location.hash = "#/calculadora";
    return;
  }
  mostrarHerramienta(h, valores);
}

// ---------------------------------------------------------------------------
// Formulario de una herramienta
// ---------------------------------------------------------------------------

function mostrarHerramienta(h, valores = {}) {
  estado.herramienta = h;
  ocultarFestejo();   // «Limpiar» y cambiar de herramienta también quitan el recuadro
  marcarActivo();
  document.title = `${h.titulo} · Neuro Power Math`;
  let primerCampo = null;
  const formulario = crear("form", { class: "formulario", novalidate: true, onsubmit: (e) => { e.preventDefault(); calcular({ festejo: true }); } });

  const filaCorta = crear("div", { class: "fila-corta" });
  for (const c of h.campos) {
    const valor = valores[c.id] ?? c.valor ?? "";
    const id = `campo-${c.id}`;
    let control;
    if (c.tipo === "opciones") {
      control = crear("select", { id, name: c.id },
        c.opciones.map(([v, t]) => crear("option", { value: v, texto: t, selected: v === String(valor) })));
    } else {
      control = crear("input", {
        id, name: c.id, value: valor, placeholder: c.placeholder || c.ejemplo || "",
        type: c.tipo === "numero" ? "number" : "text", min: c.min, max: c.max,
        autocomplete: "off", spellcheck: "false", autocapitalize: "off", inputmode: c.tipo === "numero" ? "numeric" : null,
        class: c.tipo === "expr" ? "expr" : null,
      });
    }
    const etiqueta = crear("label", { for: id }, c.etiqueta, c.unidad ? crear("span", { class: "unidad", texto: ` (${c.unidad})` }) : null);
    const bloque = crear("div", { class: `campo campo-${c.tipo} ${c.ancho === "corto" ? "corto" : ""}` }, etiqueta, control);
    if (c.tipo === "expr") {
      const vista = crear("div", { class: "vista-previa", "aria-live": "polite" });
      bloque.append(vista);
      control.addEventListener("input", () => programarVistaPrevia(control, vista, h));
      control.addEventListener("focus", () => { estado.campoActivo = control; });
      // El teclado escribe en el primer campo de fórmula de la herramienta nueva (el de la anterior ya no existe)
      if (!primerCampo) { primerCampo = control; estado.campoActivo = control; }
    }
    if (c.ancho === "corto") filaCorta.append(bloque);
    else formulario.append(bloque);
  }
  if (filaCorta.children.length) formulario.append(filaCorta);

  if (h.vista === "calculadora") {
    formulario.append(crear("div", { class: "teclado-calculadora", role: "group", "aria-label": "Teclado de la calculadora" },
      TECLADO_CALCULADORA.map(([etq, valor, mover, clase]) => crear("button", {
        type: "button", texto: etq, class: clase || "",
        title: typeof valor === "string" ? `Insertar ${valor.trim()}` : { borrar: "Borrar todo", retroceso: "Borrar el último carácter", calcular: "Calcular" }[valor.accion],
        onclick: () => (typeof valor === "string" ? insertar(valor, mover || 0) : teclaEspecial(valor.accion)),
      }))));
  } else if (h.campos.some((c) => c.tipo === "expr")) {
    formulario.append(crear("div", { class: "teclado", role: "group", "aria-label": "Teclado matemático" },
      TECLADO.map(([etq, texto, mover]) => crear("button", {
        type: "button", texto: etq, title: `Insertar ${texto.trim()}`,
        onclick: () => insertar(texto, mover || 0),
      }))));
  }

  formulario.append(crear("div", { class: "acciones" },
    crear("button", { type: "submit", class: "primario", id: "boton-calcular", texto: "Calcular" }),
    crear("button", { type: "button", texto: "Limpiar", onclick: () => mostrarHerramienta(h) }),
    crear("button", { type: "button", texto: "Copiar enlace", title: "Enlace con estos datos para compartir",
      onclick: copiarEnlace }),
  ));

  const ejemplos = h.ejemplos?.length ? crear("div", { class: "ejemplos" },
    crear("span", { texto: h.op === "modulo" ? "Ejemplo:" : "Ejemplos:" }),
    h.ejemplos.map((ej) => crear("button", {
      type: "button", class: "chip",
      texto: h.op === "modulo" ? "Cargar valores de ejemplo" : (ej.expr ?? ej.f1 ?? Object.values(ej)[0]),
      // Un ejemplo solo llena los campos: se resuelve cuando la persona pulsa «Calcular»
      onclick: () => {
        rellenar(ej);
        $("#resultado").replaceChildren();
        ocultarFestejo();
        $("#boton-calcular").focus({ preventScroll: true });
        $("#boton-calcular").scrollIntoView({ block: "nearest", behavior: "smooth" });
      },
    }))) : null;

  $("#contenido").replaceChildren(
    crear("header", { class: "encabezado-herramienta" },
      crear("h1", { texto: h.titulo }), h.descripcion ? crear("p", { texto: h.descripcion }) : null),
    crear("section", { class: "tarjeta" }, formulario, ejemplos),
    crear("section", { id: "resultado", "aria-live": "polite" }),
  );
  actualizarBotones();
  refrescarVistasPrevias();
  if (Object.keys(valores).length && h.campos.some((c) => valores[c.id])) calcular();
}

function valoresFormulario() {
  const datos = {};
  for (const c of estado.herramienta.campos) {
    const el = document.getElementById(`campo-${c.id}`);
    if (el) datos[c.id] = el.value;
  }
  return datos;
}

function rellenar(valores) {
  for (const c of estado.herramienta.campos) {
    const el = document.getElementById(`campo-${c.id}`);
    if (!el) continue;
    el.value = valores[c.id] ?? c.valor ?? "";
  }
  refrescarVistasPrevias();
}

function insertar(texto, mover) {
  const campo = estado.campoActivo;
  if (!campo || !document.contains(campo)) return;
  const inicio = campo.selectionStart ?? campo.value.length;
  const fin = campo.selectionEnd ?? campo.value.length;
  // x² y xⁿ sin nada que elevar antes del cursor: se inserta x^… en lugar de un ^ suelto
  if (texto.startsWith("^") && !/[\w)|π.!'′]\s*$/.test(campo.value.slice(0, inicio))) texto = "x" + texto;
  campo.value = campo.value.slice(0, inicio) + texto + campo.value.slice(fin);
  const pos = inicio + texto.length + mover;
  if (enfocarCampo()) campo.focus();
  campo.setSelectionRange(pos, pos);
  campo.dispatchEvent(new Event("input"));
}

// C, ⌫ e = de la calculadora numérica
function teclaEspecial(accion) {
  const campo = estado.campoActivo;
  if (!campo || !document.contains(campo)) return;
  if (accion === "calcular") {
    if (!$("#boton-calcular").disabled) $(".formulario").requestSubmit($("#boton-calcular"));
    return;
  }
  if (accion === "borrar") {
    campo.value = "";
    $("#resultado").replaceChildren();
    ocultarFestejo();
  } else {
    const inicio = campo.selectionStart ?? campo.value.length;
    const fin = campo.selectionEnd ?? campo.value.length;
    // Se borra la selección o el carácter anterior (los operadores llevan espacios: se borran juntos)
    let desde = inicio === fin ? Math.max(0, inicio - 1) : inicio;
    if (inicio === fin && campo.value[desde] === " ") desde = campo.value.slice(0, inicio).replace(/\s*\S\s*$/, "").length;
    campo.value = campo.value.slice(0, desde) + campo.value.slice(fin);
    campo.setSelectionRange(desde, desde);
  }
  if (enfocarCampo()) campo.focus();
  campo.dispatchEvent(new Event("input"));
}

// En la calculadora con pantalla táctil no se enfoca el campo: así no se abre el teclado del
// teléfono encima del teclado de la calculadora.
function enfocarCampo() {
  return !(estado.herramienta?.vista === "calculadora" && matchMedia("(pointer: coarse)").matches);
}

function actualizarBotones() {
  const boton = $("#boton-calcular");
  if (!boton) return;
  boton.disabled = !motor.listo;
  boton.textContent = motor.listo ? "Calcular" : "Cargando motor…";
}

async function copiarEnlace() {
  const datos = Object.fromEntries(Object.entries(valoresFormulario()).filter(([, v]) => v !== ""));
  const url = `${location.origin}${location.pathname}#/${estado.herramienta.id}?${new URLSearchParams(datos)}`;
  await copiar(url, "Enlace copiado");
}

async function copiar(texto, mensaje) {
  try {
    await navigator.clipboard.writeText(texto);
    aviso(mensaje);
  } catch {
    prompt("Copia el texto:", texto);
  }
}

function aviso(texto, ms = 2200) {
  const t = $("#notificacion");
  t.textContent = texto;
  t.classList.add("visible");
  clearTimeout(aviso.t);
  aviso.t = setTimeout(() => t.classList.remove("visible"), ms);
}

// ---------------------------------------------------------------------------
// Vista previa en vivo
// ---------------------------------------------------------------------------

const temporizadores = new WeakMap();

function programarVistaPrevia(control, vista, h) {
  clearTimeout(temporizadores.get(control));
  temporizadores.set(control, setTimeout(() => vistaPrevia(control, vista, h), 300));
}

async function vistaPrevia(control, vista, h) {
  const texto = control.value.trim();
  if (!texto) { vista.replaceChildren(); vista.classList.remove("error"); return; }
  if (!motor.listo || motor.ocupado > 0) return;
  const r = await motor.ejecutar("vista_previa", { expr: texto, modo: control.name === "expr" ? h.vista || "" : "" }, 5000);
  if (control.value.trim() !== texto) return; // el usuario siguió escribiendo
  vista.classList.toggle("error", !r.ok);
  if (!r.ok) { vista.textContent = r.error; return; }
  // En la calculadora numérica SymPy ya simplifica al leer (√8 → 2√2): mostrarlo sería adelantar el
  // resultado, así que solo se avisan los errores de escritura.
  if (h.vista === "calculadora") { vista.replaceChildren(); return; }
  // En las demás herramientas se muestra cómo se interpretó lo escrito (no es el resultado)
  const formula = crear("span", { class: "formula-leida" });
  vista.replaceChildren(crear("span", { class: "rotulo", texto: "Se leyó:" }), formula);
  latex(formula, r.latex, false);
}

function refrescarVistasPrevias() {
  if (!estado.herramienta) return;
  for (const control of document.querySelectorAll("#contenido input.expr")) {
    const vista = control.parentElement.querySelector(".vista-previa");
    if (control.value.trim()) vistaPrevia(control, vista, estado.herramienta);
  }
}

// ---------------------------------------------------------------------------
// Cálculo y resultados
// ---------------------------------------------------------------------------

// festejo: solo cuando la persona pulsa «Calcular» (no con ejemplos ni enlaces compartidos)
// Desplaza la página para que el resultado quede a la vista justo debajo del recuadro de Joch
// (que está fijo arriba a la derecha) o, si no hay recuadro, debajo de la barra superior.
function irAlResultado() {
  requestAnimationFrame(() => {
    const destino = $("#resultado");
    if (!destino?.firstElementChild) return;
    const caja = document.getElementById("festejo");
    const barra = $(".barra")?.offsetHeight || 0;
    const tope = caja ? caja.offsetTop + caja.offsetHeight : barra;
    const y = destino.getBoundingClientRect().top + scrollY - tope - 12;
    const suave = !matchMedia("(prefers-reduced-motion: reduce)").matches;
    scrollTo({ top: Math.max(0, y), behavior: suave ? "smooth" : "auto" });
  });
}

async function calcular({ festejo = false } = {}) {
  const h = estado.herramienta;
  if (!h || !motor.listo) return;
  const valores = valoresFormulario();
  const datos = h.op === "modulo" ? { id: h.modulo, valores } : valores;
  const contenedor = $("#resultado");
  contenedor.replaceChildren(crear("div", { class: "tarjeta calculando" },
    crear("span", { class: "girando", "aria-hidden": "true" }),
    crear("span", { texto: "Calculando…" }),
    crear("button", { type: "button", texto: "Cancelar", onclick: () => motor.cancelar("Cálculo cancelado.") })));
  $("#boton-calcular").disabled = true;
  const r = await motor.ejecutar(h.op, datos);
  actualizarBotones();
  if (estado.herramienta !== h) return;
  mostrarResultado(r);
  if (r.ok) {
    guardarHistorial(h, valores, r);
    if (festejo) festejar();
  }
  // Al pulsar «Calcular», la pantalla baja sola hasta el resultado
  if (festejo) irAlResultado();
  history.replaceState(null, "", `#/${h.id}?${new URLSearchParams(
    Object.fromEntries(Object.entries(valores).filter(([, v]) => v !== "")))}`);
}

const ICONOS = { ok: "✓", info: "i", advertencia: "!", error: "✕" };

function mostrarResultado(r) {
  const contenedor = $("#resultado");
  estado.ultimo = r;
  if (!r.ok) {
    contenedor.replaceChildren(crear("div", { class: "tarjeta" },
      crear("div", { class: "aviso aviso-error", role: "alert" },
        crear("span", { class: "icono", texto: "✕" }), crear("div", { texto: r.error }))));
    return;
  }
  const cuerpo = crear("div", { class: "tarjeta resultado" });
  cuerpo.append(crear("div", { class: "resultado-cabecera" },
    crear("h2", { texto: r.titulo }),
    crear("div", { class: "resultado-acciones" },
      r.resultado_latex ? crear("button", { type: "button", texto: "Copiar LaTeX",
        onclick: () => copiar(r.resultado_latex, "LaTeX copiado") }) : null,
      crear("button", { type: "button", texto: "Imprimir / PDF", onclick: imprimir }))));

  for (const b of r.bloques) {
    if (b.tipo === "ecuacion") {
      const fig = crear("figure", { class: "ecuacion" });
      if (b.etiqueta) fig.append(crear("figcaption", { texto: b.etiqueta }));
      fig.append(latex(crear("div"), b.latex, true));
      cuerpo.append(fig);
    } else if (b.tipo === "pasos") {
      const lista = crear("ol");
      for (const it of b.items) {
        const li = crear("li");
        if (it.texto) li.append(crear("span", { texto: it.texto }));
        if (it.latex) li.append(latex(crear("div"), it.latex, true));
        lista.append(li);
      }
      cuerpo.append(crear("details", { class: "pasos", open: true }, crear("summary", { texto: b.titulo }), lista));
    } else if (b.tipo === "aviso") {
      cuerpo.append(crear("div", { class: `aviso aviso-${b.nivel}` },
        crear("span", { class: "icono", texto: ICONOS[b.nivel] || "i" }), crear("div", { texto: b.texto })));
    } else if (b.tipo === "tabla") {
      cuerpo.append(crear("table", { class: "tabla" }, crear("tbody", {}, b.filas.map((f) =>
        crear("tr", {}, crear("th", { texto: f.etiqueta }),
          crear("td", {}, crear("strong", { texto: f.valor }), f.unidad ? ` ${f.unidad}` : ""))))));
    }
  }
  contenedor.replaceChildren(cuerpo);
  if (r.grafica) {
    const lienzo = crear("div", { class: "grafica", role: "img", "aria-label": "Gráfica del resultado" });
    contenedor.append(crear("div", { class: "tarjeta" }, lienzo));
    dibujar(lienzo, r.grafica).catch((e) => {
      lienzo.replaceChildren(crear("p", { class: "aviso aviso-advertencia", texto: e.message }));
    });
  }
}

// ---------------------------------------------------------------------------
// Historial (se guarda solo en este navegador)
// ---------------------------------------------------------------------------

function leerHistorial() {
  try { return JSON.parse(localStorage.getItem(CLAVE_HISTORIAL)) || []; } catch { return []; }
}

function guardarHistorial(h, valores, r) {
  const lista = leerHistorial().filter((e) => !(e.id === h.id && JSON.stringify(e.valores) === JSON.stringify(valores)));
  lista.unshift({ id: h.id, titulo: h.titulo, valores, resultado: r.resultado_latex || "", fecha: Date.now() });
  try { localStorage.setItem(CLAVE_HISTORIAL, JSON.stringify(lista.slice(0, 30))); } catch { /* sin espacio */ }
}

function mostrarHistorial() {
  estado.herramienta = null;
  marcarActivo();
  const lista = leerHistorial();
  const contenido = lista.length ? crear("ul", { class: "historial" }, lista.map((e) => {
    const resumen = Object.values(e.valores).filter(Boolean).join(" · ");
    const enlace = `#/${e.id}?${new URLSearchParams(Object.fromEntries(Object.entries(e.valores).filter(([, v]) => v)))}`;
    return crear("li", {}, crear("a", { href: enlace },
      crear("strong", { texto: e.titulo }), crear("span", { class: "resumen", texto: resumen }),
      e.resultado ? latex(crear("div", { class: "historial-resultado" }), e.resultado, false) : null,
      crear("time", { texto: new Date(e.fecha).toLocaleString("es-MX") })));
  })) : crear("p", { texto: "Aún no hay cálculos. Los últimos 30 se guardan solo en este navegador." });
  $("#contenido").replaceChildren(
    crear("header", { class: "encabezado-herramienta" }, crear("h1", { texto: "Historial" }),
      crear("p", { texto: "Tus cálculos recientes, guardados en este navegador (no se envían a ningún servidor)." })),
    crear("section", { class: "tarjeta" }, contenido,
      lista.length ? crear("button", { type: "button", texto: "Borrar historial",
        onclick: () => { localStorage.removeItem(CLAVE_HISTORIAL); mostrarHistorial(); } }) : null));
}

// ---------------------------------------------------------------------------
// Ayuda
// ---------------------------------------------------------------------------

function mostrarAyuda() {
  estado.herramienta = null;
  marcarActivo();
  $("#contenido").replaceChildren($("#plantilla-ayuda").content.cloneNode(true));
  for (const el of document.querySelectorAll("#contenido [data-tex]")) latex(el, el.dataset.tex, false);
}

// ---------------------------------------------------------------------------
// Inicio
// ---------------------------------------------------------------------------

// Impresión: las gráficas se repintan en blanco y negro legible antes de imprimir
// window.print() se llama en el mismo instante del toque: Safari en iPhone bloquea en silencio la
// impresión si antes hay una espera (await). Plotly repinta la gráfica de forma inmediata.
let imprimiendo = false;
function imprimir() {
  imprimiendo = true;
  let abrio = false;
  const marcar = () => { abrio = true; };
  window.addEventListener("beforeprint", marcar, { once: true });
  repintarGraficas(true);
  try { window.print(); } catch { /* algunos navegadores integrados no permiten imprimir */ }
  // Si el navegador no abrió la ventana de impresión, se explica cómo hacerlo a mano
  setTimeout(() => {
    window.removeEventListener("beforeprint", marcar);
    if (abrio) return;
    imprimiendo = false;
    repintarGraficas(false);
    aviso(/iPhone|iPad|iPod/.test(navigator.userAgent)
      ? "Si no se abrió la impresión: toca Compartir (⬆) → Imprimir. Para guardar PDF, en esa pantalla toca Compartir otra vez → Guardar en Archivos."
      : "Tu navegador no abrió la impresión: usa Ctrl+P (⌘P en Mac) y elige «Guardar como PDF».", 9000);
  }, 1500);
}
window.addEventListener("beforeprint", () => { if (!imprimiendo) repintarGraficas(true); });
window.addEventListener("afterprint", () => { imprimiendo = false; repintarGraficas(false); });

// El menú lateral se coloca justo debajo de la barra, mida lo que mida
const barra = $(".barra");
new ResizeObserver(() => document.documentElement.style.setProperty("--alto-barra", `${barra.offsetHeight}px`)).observe(barra);

$("#boton-menu").addEventListener("click", () => document.body.classList.toggle("menu-abierto"));
$("#boton-tema").addEventListener("click", () => {
  const raiz = document.documentElement;
  const oscuro = raiz.dataset.tema !== "claro";   // la interfaz cyberpunk arranca en modo noche
  raiz.dataset.tema = oscuro ? "claro" : "oscuro";
  localStorage.setItem("npm-tema", raiz.dataset.tema);
  if (estado.ultimo?.grafica && estado.herramienta) mostrarResultado(estado.ultimo);
});
window.addEventListener("hashchange", navegar);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && motor.ocupado > 0) motor.cancelar("Cálculo cancelado.");
});

construirMenu();
navegar();
iniciarMusica($("#boton-musica"));
$("#boton-salir").addEventListener("click", salir);
