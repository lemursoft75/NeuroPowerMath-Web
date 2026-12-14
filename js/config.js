// Versiones fijas de las bibliotecas que se cargan desde la CDN.
export const PYODIDE_URL = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";
export const KATEX_URL = "https://cdn.jsdelivr.net/npm/katex@0.16.22/dist/";
export const PLOTLY_URL = "https://cdn.jsdelivr.net/npm/plotly.js-dist-min@3.3.1/plotly.min.js";

// Archivos de Python que se copian al sistema de archivos de Pyodide.
export const ARCHIVOS_PY = [
  "api.py",
  "nucleo/__init__.py",
  "nucleo/parser.py",
  "nucleo/calculo.py",
  "nucleo/pasos.py",
  "nucleo/graficas.py",
  "nucleo/electrica.py",
  "nucleo/ingenieria.py",
];

// Se cambia en cada versión para que el navegador no use archivos viejos.
export const VERSION = "1.0.0";

// Tiempo máximo de un cálculo antes de cancelarlo (milisegundos).
export const TIEMPO_MAXIMO_MS = 45000;
