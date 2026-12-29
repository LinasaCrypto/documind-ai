#!/bin/sh
# Tambien sirve en Linux.
cd "$(dirname "$0")" || exit 1

sirve() {
  command -v "$1" >/dev/null 2>&1 && "$1" -c 'import sys; sys.exit(sys.version_info < (3, 11))' >/dev/null 2>&1
}

PY=""
for version in 3.14 3.13 3.12 3.11; do
  for carpeta in "" /opt/homebrew/bin/ /usr/local/bin/ "/Library/Frameworks/Python.framework/Versions/$version/bin/"; do
    if [ -z "$PY" ] && sirve "${carpeta}python$version"; then PY="${carpeta}python$version"; fi
  done
done
# El python3 de Apple abre una ventana de instalacion si faltan sus herramientas: solo se prueba si estan.
if [ -z "$PY" ] && { [ "$(uname)" != Darwin ] || [ "$(command -v python3)" != /usr/bin/python3 ] \
  || xcode-select -p >/dev/null 2>&1; } && sirve python3; then
  PY=python3
fi

if [ -n "$PY" ]; then
  "$PY" iniciar.py
else
  echo "Este proyecto necesita Python 3.11 o superior."
  echo "Instalalo desde la pagina que se va a abrir y vuelve a abrir este archivo."
  open https://www.python.org/downloads/macos/ 2>/dev/null || echo "https://www.python.org/downloads/"
fi

printf '\nPulsa Enter para cerrar. '
read -r _
