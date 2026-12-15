// Web Worker: ejecuta Python (Pyodide + SymPy) fuera del hilo principal para
// que la página nunca se congele. Si un cálculo excede el tiempo máximo, el
// hilo principal termina este worker y crea otro.
import { PYODIDE_URL, ARCHIVOS_PY, VERSION } from "./config.js?v=1.6.0";

let api = null;

function progreso(texto) {
  self.postMessage({ tipo: "progreso", texto });
}

async function iniciar() {
  progreso("Descargando el intérprete de Python…");
  const { loadPyodide } = await import(PYODIDE_URL + "pyodide.mjs");
  const pyodide = await loadPyodide({ indexURL: PYODIDE_URL });

  progreso("Cargando SymPy (cálculo simbólico)…");
  await pyodide.loadPackage(["sympy"]);

  progreso("Cargando el motor matemático…");
  pyodide.FS.mkdirTree("/app/nucleo");
  await Promise.all(ARCHIVOS_PY.map(async (archivo) => {
    const url = new URL(`../py/${archivo}?v=${VERSION}`, import.meta.url);
    const respuesta = await fetch(url);
    if (!respuesta.ok) throw new Error(`No se pudo descargar ${archivo} (${respuesta.status})`);
    pyodide.FS.writeFile(`/app/${archivo}`, await respuesta.text());
  }));
  pyodide.runPython("import sys; sys.path.insert(0, '/app')");
  api = pyodide.pyimport("api");

  progreso("Preparando…");
  // Calentamiento: importa los módulos pesados de SymPy una sola vez.
  api.ejecutar("integrar", JSON.stringify({ expr: "x" }));
  self.postMessage({ tipo: "listo" });
}

const inicio = iniciar().catch((error) => {
  self.postMessage({ tipo: "fallo", texto: String(error && error.message || error) });
  throw error;
});

self.onmessage = async (evento) => {
  const { id, op, datos } = evento.data;
  try {
    await inicio;
    const texto = api.ejecutar(op, JSON.stringify(datos || {}));
    self.postMessage({ id, resultado: JSON.parse(texto) });
  } catch (error) {
    self.postMessage({ id, resultado: { ok: false, error: String(error && error.message || error) } });
  }
};
