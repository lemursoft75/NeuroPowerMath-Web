"""Todas las URL locales llevan la misma ?v=: si no, Safari puede mezclar archivos nuevos con copias viejas."""
import pathlib
import re

RAIZ = pathlib.Path(__file__).resolve().parent.parent


def test_todos_los_archivos_llevan_la_version_actual():
    version = re.search(r'VERSION = "([^"]+)"', (RAIZ / "js" / "config.js").read_text()).group(1)
    archivos = [RAIZ / "index.html", *(RAIZ / "js").glob("*.js")]
    sin_version, otra_version = [], []
    for archivo in archivos:
        texto = archivo.read_text(encoding="utf-8")
        for ruta in re.findall(r'from\s+"(\./[^"]+)"', texto) + re.findall(r'new URL\("(\./[^"]+)"', texto):
            if "?v=" not in ruta:
                sin_version.append(f"{archivo.name}: {ruta}")
        otra_version += [f"{archivo.name}: {v}" for v in re.findall(r"\?v=(\d+\.\d+\.\d+)", texto) if v != version]
    assert not sin_version, f"Rutas sin ?v= (usa python tools/version.py X.Y.Z): {sin_version}"
    assert not otra_version, f"Versiones distintas de {version}: {otra_version}"


def test_todos_los_archivos_python_se_descargan_en_el_navegador():
    # El worker solo descarga los archivos listados en ARCHIVOS_PY: si falta uno, el motor no arranca
    import re
    from pathlib import Path
    raiz = Path(__file__).resolve().parent.parent
    config = (raiz / "js" / "config.js").read_text(encoding="utf-8")
    listados = set(re.findall(r'"((?:nucleo/)?\w+\.py)"', config))
    existentes = {str(p.relative_to(raiz / "py")) for p in (raiz / "py").rglob("*.py")}
    assert existentes <= listados, f"faltan en ARCHIVOS_PY: {sorted(existentes - listados)}"
