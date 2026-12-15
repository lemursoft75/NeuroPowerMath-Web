// Gráficas interactivas con Plotly (se carga solo cuando hace falta).
import { PLOTLY_URL } from "./config.js?v=1.6.0";

let cargaPlotly = null;

function cargarPlotly() {
  if (window.Plotly) return Promise.resolve(window.Plotly);
  cargaPlotly ??= new Promise((resolver, rechazar) => {
    const script = document.createElement("script");
    script.src = PLOTLY_URL;
    script.onload = () => resolver(window.Plotly);
    script.onerror = () => {
      cargaPlotly = null;
      rechazar(new Error("No se pudo cargar la biblioteca de gráficas."));
    };
    document.head.appendChild(script);
  });
  return cargaPlotly;
}

// Paleta para imprimir/PDF: fondo blanco y trazos oscuros que se distinguen en papel
const PALETA_IMPRESION = { texto: "#000000", suave: "#333333", rejilla: "#d9d9d9", fondo: "#ffffff",
  series: ["#0057b8", "#c1008f", "#a66f00", "#0b7a45", "#d0560a", "#6b3fd6"] };

function colores(imprimir = false) {
  if (imprimir) return PALETA_IMPRESION;
  const css = getComputedStyle(document.documentElement);
  const v = (nombre) => css.getPropertyValue(nombre).trim();
  return {
    texto: v("--texto"), suave: v("--texto-suave"), rejilla: v("--borde"), fondo: v("--panel"),
    series: [v("--serie-1"), v("--serie-2"), v("--serie-3"), v("--serie-4"), v("--serie-5"), v("--serie-6")],
  };
}

function diseñoBase(c) {
  const eje = { gridcolor: c.rejilla, zerolinecolor: c.suave, zerolinewidth: 1.5, color: c.suave };
  return {
    paper_bgcolor: c.fondo, plot_bgcolor: c.fondo, font: { color: c.texto, family: "inherit" },
    margin: { l: 50, r: 20, t: 20, b: 40 }, xaxis: { ...eje }, yaxis: { ...eje },
    legend: { orientation: "h", y: -0.15 }, hovermode: "closest",
  };
}

const configuracion = { responsive: true, displaylogo: false, locale: "es",
  modeBarButtonsToRemove: ["select2d", "lasso2d"],
  toImageButtonOptions: { format: "png", filename: "neuro-power-math", scale: 2 } };

function grafica2d(g, c) {
  const trazas = g.trazas.map((t, i) => {
    const color = c.series[i % c.series.length];
    const traza = { x: t.x, y: t.y, name: t.nombre, mode: "lines", connectgaps: false,
      line: { color, width: 2.5, dash: t.punteada ? "dash" : "solid" } };
    if (t.relleno) {
      Object.assign(traza, { fill: "tozeroy", line: { width: 0, color }, fillcolor: color + "40",
        hoverinfo: "skip", showlegend: true });
    }
    return traza;
  });
  for (const p of g.puntos || []) {
    trazas.push({ x: [p.x], y: [p.y], name: p.nombre, mode: "markers",
      marker: { size: 10, color: p.hueco ? c.fondo : c.texto, line: { color: c.texto, width: 2 } } });
  }
  const diseño = diseñoBase(c);
  if (g.rango_y) diseño.yaxis.range = g.rango_y;
  return { trazas, diseño };
}

function escena(c) {
  const eje = { gridcolor: c.rejilla, color: c.suave, backgroundcolor: c.fondo, showbackground: true };
  return { xaxis: { ...eje, title: "x" }, yaxis: { ...eje, title: "y" }, zaxis: { ...eje, title: "z" },
    aspectmode: "cube", camera: { eye: { x: 1.6, y: -1.6, z: 1.1 } } };
}

function graficaSuperficie(g, c) {
  const diseño = { ...diseñoBase(c), scene: escena(c), margin: { l: 0, r: 0, t: 0, b: 0 } };
  return { trazas: [{ type: "surface", x: g.x, y: g.y, z: g.z, colorscale: "Viridis",
    colorbar: { thickness: 12 }, contours: { z: { show: true, usecolormap: true, project: { z: true } } } }], diseño };
}

function graficaSolido(g, c) {
  // Superficie de revolución alrededor del eje x: (x, r cos θ, r sin θ)
  const n = 48;
  const angulos = Array.from({ length: n + 1 }, (_, k) => (2 * Math.PI * k) / n);
  const malla = (radios) => ({
    x: angulos.map(() => g.x),
    y: angulos.map((t) => radios.map((r) => (r == null ? null : Math.abs(r) * Math.cos(t)))),
    z: angulos.map((t) => radios.map((r) => (r == null ? null : Math.abs(r) * Math.sin(t)))),
  });
  const trazas = [{ type: "surface", ...malla(g.r), colorscale: "Plasma", showscale: false, opacity: 0.9, name: "exterior" }];
  if (g.r_int) trazas.push({ type: "surface", ...malla(g.r_int), colorscale: "Blues", showscale: false, opacity: 0.9, name: "interior" });
  const diseño = { ...diseñoBase(c), scene: { ...escena(c), aspectmode: "data" }, margin: { l: 0, r: 0, t: 0, b: 0 } };
  return { trazas, diseño };
}

function construir(grafica, c) {
  return grafica.tipo === "superficie" ? graficaSuperficie(grafica, c)
    : grafica.tipo === "solido" ? graficaSolido(grafica, c)
    : grafica2d(grafica, c);
}

export async function dibujar(contenedor, grafica) {
  const Plotly = await cargarPlotly();
  const { trazas, diseño } = construir(grafica, colores());
  contenedor._grafica = grafica;
  await Plotly.newPlot(contenedor, trazas, diseño, configuracion);
}

/** Vuelve a pintar todas las gráficas visibles con la paleta de pantalla o la de impresión. */
export function repintarGraficas(imprimir = false) {
  if (!window.Plotly) return Promise.resolve();
  const c = colores(imprimir);
  return Promise.all([...document.querySelectorAll(".grafica")].filter((d) => d._grafica).map((d) => {
    const { trazas, diseño } = construir(d._grafica, c);
    return window.Plotly.react(d, trazas, diseño, configuracion);
  }));
}

export function limpiar(contenedor) {
  if (window.Plotly) window.Plotly.purge(contenedor);
  contenedor.innerHTML = "";
}
