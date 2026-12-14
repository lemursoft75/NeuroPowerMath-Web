# Neuro Power Math — versión web

**Calculadora simbólica y de ingeniería que funciona en el navegador.** No hay nada que instalar: se abre un
enlace y funciona en computadoras de laboratorio, tabletas y celulares.

by **Xibalba Tech**

## Abrir la app

- **Enlace principal: https://neuropowermath-web.netlify.app** (funciona con Wi-Fi y con datos móviles).
- Enlace alternativo: https://lemursoft75.github.io/NeuroPowerMath-Web/ (en algunas compañías móviles no abre
  sin Wi-Fi).

Las dos copias se actualizan solas con cada cambio en `main`.

## Qué hace

| Área | Herramientas |
|---|---|
| Cálculo | Derivadas (orden *n* y parciales), integral indefinida con técnica y pasos, integral definida (detecta impropias), integral doble en regiones generales, sólidos de revolución (discos y arandelas), límites, series de Taylor, revisión de primitivas |
| Álgebra | Ecuaciones (reales, complejas y numéricas), sistemas de *n* ecuaciones (forma matricial y Cramer), evaluación con precisión arbitraria |
| Ecuaciones diferenciales | Solución general o con condiciones iniciales, clasificación del método, ecuación característica |
| Gráficas | Hasta 6 funciones, zoom interactivo, superficies 3D |
| Eléctrica | Resistencias, ley de Ohm, Y↔Δ, divisor de voltaje, conductor y termomagnético (NOM-001-SEDE) |
| Mecánica | Presión hidrostática, trabajo isobárico, movimiento circular, momento de una fuerza |
| Civil | Reacciones en viga simplemente apoyada, inercia de sección rectangular, carga equivalente, unidades de fuerza |
| Economía y finanzas | Pronóstico por regresión, interés compuesto, VPN/TIR/recuperación, amortización, punto de equilibrio, costo marginal |

Además: vista previa de la fórmula mientras escribes, teclado matemático, **Copiar LaTeX**, **Copiar enlace**
(para compartir un ejercicio con sus datos), **Imprimir / PDF**, historial local, interfaz cyberpunk con modo
noche/día, cinemática de bienvenida y música de fondo que se puede silenciar.

Los PDF e impresiones usan una hoja aparte: fondo blanco, texto negro, sin efectos de neón y gráficas con
colores oscuros, para que se lean bien en papel.

## Por qué es confiable

- **Cálculo exacto con [SymPy](https://www.sympy.org/)**, el sistema de álgebra computacional de Python.
- **Todo se verifica:** las integrales se derivan de vuelta, las soluciones se sustituyen y las ecuaciones
  diferenciales se comprueban con `checkodesol`. Si algo no se puede verificar, la app lo dice con un aviso.
- **Detecta casos delicados:** integrales impropias divergentes, raíces complejas, funciones sin primitiva
  elemental (erf, Si…), límites laterales distintos.
- **Pruebas automáticas:** 121 pruebas del núcleo con resultados de referencia y una prueba de punta a punta en
  Chromium que carga Pyodide real, en cada cambio (GitHub Actions).
- **Entrada segura:** las expresiones se validan con lista blanca; no se puede ejecutar código.
- **Privacidad:** todo corre en el navegador del usuario. No hay servidor ni cuentas; el historial queda en el
  equipo.

## Arquitectura

```
index.html, css/, js/      Interfaz (JavaScript sin dependencias de compilación)
  js/worker.js             Web Worker que ejecuta Python con Pyodide (la página nunca se congela)
  js/motor.js              Envía cálculos al worker; los cancela a los 45 s o con Esc
py/api.py                  Operaciones que usa la interfaz (devuelven JSON con LaTeX)
py/nucleo/                 Motor matemático en Python: parser seguro, cálculo, pasos, ingeniería
tests/                     Pruebas del núcleo (pytest)
e2e/navegador.mjs          Prueba de punta a punta en Chromium
```

Bibliotecas cargadas desde jsDelivr con versión fija: Pyodide 314.0.8 (Python 3.14, SymPy 1.14), KaTeX 0.16.22 y
Plotly 3.3.1. La primera visita descarga unos 20–25 MB (sobre todo Python y SymPy); después quedan en la caché del navegador y la app inicia en pocos segundos.

## Desarrollo

```bash
# Servir la app localmente
python3 -m http.server 8000      # y abrir http://localhost:8000

# Pruebas del núcleo
pip install -r requirements-dev.txt
python -m pytest -q

# Prueba de punta a punta (Chromium)
npm install && npx playwright install chromium
node e2e/navegador.mjs
```

Para agregar un módulo de ingeniería basta con escribir la función y registrarla en `MODULOS` dentro de
`py/nucleo/ingenieria.py`: la interfaz dibuja el formulario sola.

## Publicar una versión nueva

Antes de subir cambios de JavaScript o CSS, sube el número de versión:

```bash
python tools/version.py 1.3.4
```

Así cada archivo se pide con una URL nueva (`?v=1.3.4`) y los teléfonos no siguen usando copias viejas
guardadas en caché. Una prueba (`tests/test_version.py`) falla si algún archivo queda sin versión.

## Publicación

El flujo `.github/workflows/pages.yml` publica el sitio en GitHub Pages en cada push a `main`.
Para activarlo: **Settings → Pages → Source: GitHub Actions**. En repositorios privados, GitHub Pages requiere un
plan de pago (GitHub Pro, Team o Enterprise); con un repositorio público es gratis.

## Copia en otro servidor (Netlify o Cloudflare)

Algunas compañías móviles no abren GitHub Pages (`github.io`) ni Cloudflare Workers (`workers.dev`) sin Wi-Fi.
Por eso la app se publica también en **Netlify** (https://neuropowermath-web.netlify.app), que sí abre con datos
móviles y se actualiza solo con cada cambio:

- **Cloudflare Pages:** Workers & Pages → Create → Pages → Connect to Git → elige `NeuroPowerMath-Web`.
  Build command: `bash tools/construir_sitio.sh` · Build output directory: `_site`.
- **Cloudflare Workers:** la configuración está en `wrangler.jsonc` (Build command:
  `bash tools/construir_sitio.sh` · Deploy command: `npx wrangler deploy`).
- **Netlify:** Add new site → Import from Git → elige `NeuroPowerMath-Web`. La configuración ya está en
  `netlify.toml`.

`tools/construir_sitio.sh` arma la carpeta `_site/` con solo los archivos de la app; GitHub Pages usa el mismo script.

## Aviso

Los módulos de ingeniería son de uso educativo. La selección de conductores y protecciones usa la
NOM-001-SEDE-2012 (Tabla 310-15(b)(16) y art. 240-4(d)) con supuestos simplificados; un proyecto real debe
validarlo un profesional con la norma vigente.

## Licencia

Código bajo licencia [MIT](LICENSE) © 2026 Xibalba Tech: puedes usarlo, modificarlo y redistribuirlo, siempre que conserves el aviso de copyright y la licencia.

Pyodide (Python + SymPy), Plotly, KaTeX y las tipografías (Orbitron y Share Tech Mono, licencia SIL OFL 1.1)
se sirven desde este mismo sitio (`vendor/` y `assets/fuentes/`), sin depender de ninguna CDN externa: así la app
funciona aunque una CDN vaya lenta o no responda (por ejemplo con datos móviles). Las bibliotecas
conservan sus propias licencias: Pyodide (MPL-2.0), SymPy (BSD-3), mpmath (BSD-3), KaTeX (MIT) y Plotly.js (MIT).
