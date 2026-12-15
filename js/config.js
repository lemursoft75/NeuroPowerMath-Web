// Pyodide (Python + SymPy) se sirve desde el propio sitio: no depende de una CDN externa,
// que con datos móviles podía tardar mucho o no responder.
export const PYODIDE_URL = new URL("../vendor/pyodide-314.0.8/", import.meta.url).href;
export const KATEX_URL = "vendor/katex/";   // servido desde el propio sitio
export const PLOTLY_URL = "vendor/plotly-3.3.1/plotly.min.js";   // también desde el propio sitio

// Archivos de Python que se copian al sistema de archivos de Pyodide.
export const ARCHIVOS_PY = [
  "api.py",
  "nucleo/__init__.py",
  "nucleo/parser.py",
  "nucleo/calculo.py",
  "nucleo/pasos.py",
  "nucleo/trig.py",
  "nucleo/graficas.py",
  "nucleo/electrica.py",
  "nucleo/ingenieria.py",
];

// Se cambia en cada versión para que el navegador no use archivos viejos.
export const VERSION = "1.6.0";

// Tiempo máximo de un cálculo antes de cancelarlo (milisegundos).
export const TIEMPO_MAXIMO_MS = 45000;
