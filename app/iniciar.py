"""Menú de inicio para usar la aplicación en este equipo, sin escribir comandos."""

import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from getpass import getpass
from pathlib import Path

from dotenv import dotenv_values

ENV = Path(".env")
PUERTOS = range(8000, 8030)
MENU = """
  1. Probar con datos de ejemplo
  2. Usar con mis datos
  3. Abrir la configuración (claves y conexiones)
"""


def principal() -> None:
    if not ENV.exists():
        shutil.copy(".env.example", ENV)
    opcion = elegir()
    # Cada modo tiene su propia base: lo de ejemplo nunca se mezcla con lo tuyo.
    os.environ["DATOS_DEMO"] = "1" if opcion == "1" else ""
    os.environ["RUTA_BD"] = "datos/ejemplo.db" if opcion == "1" else "datos/mis-datos.db"
    from app import proyecto

    abierto, libre = buscar_puerto(proyecto.NOMBRE)
    if abierto:
        print(f"\n{proyecto.NOMBRE} ya está abierto en otra ventana. Ciérrala antes si quieres cambiar de modo.")
        webbrowser.open(f"http://localhost:{abierto}")
        return
    if not libre:
        raise SystemExit("No hay puertos libres. Cierra otros proyectos y vuelve a intentar.")
    direccion = f"http://localhost:{libre}"
    if (dotenv_values(ENV).get("URL_PUBLICA") or "").startswith("http://localhost"):
        os.environ["URL_PUBLICA"] = direccion
    if opcion == "2":
        primera_cuenta(proyecto)
    else:
        mostrar_cuentas(proyecto)
    servir(direccion, libre)


def elegir() -> str:
    while True:
        print(MENU)
        opcion = input("Escribe 1, 2 o 3 y pulsa Enter: ").strip()
        if opcion == "3":
            abrir_configuracion()
        elif opcion in {"1", "2"}:
            return opcion


def abrir_configuracion() -> None:
    print("\nPega tus claves después de cada signo =, guarda el archivo y ciérralo.")
    if sys.platform == "win32":
        subprocess.run(["notepad", str(ENV)])
    elif sys.platform == "darwin":
        subprocess.run(["open", "-W", "-e", str(ENV)])
    else:
        print(f"Archivo: {ENV.resolve()}")


def buscar_puerto(nombre: str) -> tuple[int | None, int | None]:
    """Devuelve (puerto donde ya está abierta esta aplicación, primer puerto libre)."""
    libre = None
    for puerto in PUERTOS:
        with socket.socket() as prueba:
            prueba.settimeout(0.3)
            ocupado = prueba.connect_ex(("127.0.0.1", puerto)) == 0
        if not ocupado:
            libre = libre or puerto
        elif _titulo(puerto) == nombre:
            return puerto, libre
        # Las copias abiertas usan puertos seguidos: tres libres bastan para dejar de buscar.
        if libre and puerto >= libre + 3:
            break
    return None, libre


def _titulo(puerto: int) -> str:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/openapi.json", timeout=2) as respuesta:
            return json.load(respuesta)["info"]["title"]
    except (OSError, ValueError, KeyError, TypeError):
        return ""


def primera_cuenta(proyecto) -> None:
    from pydantic import ValidationError

    from app import bd, cuentas

    bd.migrar()
    with bd.transaccion(escribir=False) as con:
        if bd.fila(con, "SELECT 1 FROM usuarios WHERE rol = ?", proyecto.ROL_ADMIN):
            return
    print("\nEs la primera vez. Crea la cuenta que administra la aplicación.")
    while True:
        nombre, correo = input("Tu nombre: "), input("Tu correo: ")
        clave = getpass("Una contraseña de 8 letras o más (no se verá al escribir): ")
        if clave != getpass("Repite la contraseña: "):
            print("\nLas contraseñas no coinciden. Empecemos de nuevo.")
            continue
        try:
            datos = cuentas.Registro(nombre=nombre, correo=correo, clave=clave)
        except ValidationError as error:
            campo = {"nombre": "el nombre", "correo": "el correo", "clave": "la contraseña"}
            print(f"\nRevisa {campo[error.errors()[0]['loc'][0]]}. Empecemos de nuevo.")
            continue
        break
    with bd.transaccion() as con:
        cuentas.crear_usuario(con, datos.nombre, datos.correo, datos.clave, proyecto.ROL_ADMIN)
    print("\nCuenta creada. Entra con ese correo y esa contraseña.")
    if proyecto.ROL_REGISTRO:
        print("Esa cuenta administra a las demás. Para usar la aplicación, pulsa «Crear una cuenta» en la página.")


def mostrar_cuentas(proyecto) -> None:
    from app.cuentas import CLAVE_DEMO

    print(f"\nCuentas de ejemplo, con la contraseña {CLAVE_DEMO}:")
    for _, correo, rol in proyecto.CUENTAS_DEMO:
        print(f"  {correo}  ({proyecto.ROLES[rol]})")


def servir(direccion: str, puerto: int) -> None:
    import uvicorn

    def abrir_navegador() -> None:
        for _ in range(120):
            time.sleep(0.5)
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{puerto}/api/salud", timeout=2).close()
            except OSError:
                continue
            print(f"\nListo: {direccion}\nDeja esta ventana abierta mientras lo uses. Para apagarlo, ciérrala.")
            webbrowser.open(direccion)
            return

    threading.Thread(target=abrir_navegador, daemon=True).start()
    # Solo se puede entrar desde este equipo.
    uvicorn.run("app.main:app", host="127.0.0.1", port=puerto, log_level="warning")


if __name__ == "__main__":
    try:
        principal()
    except (KeyboardInterrupt, EOFError):
        pass
