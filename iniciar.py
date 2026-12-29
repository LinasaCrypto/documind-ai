"""Prepara el proyecto la primera vez y lo abre. Lo usan los archivos «Abrir en Windows» y «Abrir en Mac».

Solo necesita Python: instala lo demás en un entorno aparte, sin tocar el resto del equipo.
"""

import hashlib
import os
import subprocess
import sys
import venv
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
EN_WINDOWS = os.name == "nt"


def carpeta_entorno() -> Path:
    if not EN_WINDOWS:
        return RAIZ / ".venv"
    # Windows limita las rutas a 260 letras y algunas bibliotecas tienen nombres largos:
    # el entorno va en una carpeta corta, distinta para cada copia del proyecto.
    marca = hashlib.sha256(str(RAIZ).lower().encode()).hexdigest()[:8]
    local = Path(os.environ.get("LOCALAPPDATA") or Path.home())
    return local / "proyectos-venv" / f"{RAIZ.name[:20]}-{marca}"


def preparar() -> Path:
    """Crea el entorno e instala las bibliotecas. Si ya está al día, no hace nada."""
    entorno = carpeta_entorno()
    python = entorno / ("Scripts/python.exe" if EN_WINDOWS else "bin/python")
    listo = entorno / ".listo"
    huella = hashlib.sha256((RAIZ / "requirements.txt").read_bytes() + sys.version.encode()).hexdigest()
    if listo.exists() and listo.read_text() == huella and _funciona(python):
        return python
    print("Preparando el proyecto. La primera vez tarda unos minutos y necesita internet...")
    listo.unlink(missing_ok=True)
    if not _funciona(python):
        venv.create(entorno, with_pip=True, clear=True)
    orden = [python, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-r", "requirements.txt"]
    if subprocess.run(orden, cwd=RAIZ).returncode:
        raise SystemExit("\nNo se pudo instalar. Revisa tu conexión a internet y vuelve a abrir este archivo.")
    listo.write_text(huella)
    return python


def _funciona(python: Path) -> bool:
    """Un entorno copiado de otro equipo, o cuyo Python se desinstaló, no arranca y se rehace."""
    try:
        return subprocess.run([python, "-c", ""], capture_output=True).returncode == 0
    except OSError:
        return False


if __name__ == "__main__":
    if sys.version_info < (3, 11):
        raise SystemExit("Hace falta Python 3.11 o superior: https://www.python.org/downloads/")
    try:
        sys.exit(subprocess.run([preparar(), "-m", "app.iniciar"], cwd=RAIZ).returncode)
    except KeyboardInterrupt:
        pass
