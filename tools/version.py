"""Sube la versión de la app en todos los lugares donde se usa para evitar caché vieja.

Uso:  python tools/version.py 1.3.3

Cambia ?v=… en index.html y en los import de js/*.js, y VERSION en js/config.js.
Safari guarda los módulos JavaScript en caché: si un archivo cambia sin que cambie
su URL, el teléfono puede seguir usando la copia vieja.
"""
import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
version = sys.argv[1]
assert re.fullmatch(r"\d+\.\d+\.\d+", version), "Formato: 1.2.3"

archivos = [RAIZ / "index.html", *sorted((RAIZ / "js").glob("*.js"))]
for archivo in archivos:
    texto = archivo.read_text(encoding="utf-8")
    nuevo = re.sub(r"\?v=\d+\.\d+\.\d+", f"?v={version}", texto)
    # import … from "./x.js"  ->  "./x.js?v=…"  (solo rutas locales sin versión)
    nuevo = re.sub(r'(from\s+"\./[\w-]+\.js)(")', rf"\1?v={version}\2", nuevo)
    nuevo = re.sub(r'(new URL\("\./worker\.js)(")', rf"\1?v={version}\2", nuevo)
    if archivo.name == "config.js":
        nuevo = re.sub(r'VERSION = "[^"]+"', f'VERSION = "{version}"', nuevo)
    if nuevo != texto:
        archivo.write_text(nuevo, encoding="utf-8")
        print("actualizado:", archivo.relative_to(RAIZ))
