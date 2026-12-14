#!/usr/bin/env bash
# Copia en _site/ solo los archivos que sirve la app (sin pruebas ni herramientas).
# Lo usan GitHub Pages, Cloudflare Pages y Netlify, para que las tres copias sean idénticas.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf _site
mkdir _site
cp -r index.html css js py assets vendor _site/
touch _site/.nojekyll
# Cabeceras para Cloudflare Pages y Netlify: el motor (archivos con versión fija) se guarda en caché
cat > _site/_headers <<'CAB'
/vendor/*
  Cache-Control: public, max-age=604800
/*.wasm
  Content-Type: application/wasm
CAB
echo "Sitio listo en _site/ ($(du -sh _site | cut -f1))"
