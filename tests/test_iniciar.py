"""Inicio con doble clic."""

import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from app import bd, iniciar, proyecto

RAIZ = Path(iniciar.__file__).parent.parent


@pytest.fixture
def responder(monkeypatch):
    """Contesta las preguntas en orden, como si alguien las escribiera."""

    def preparar(*textos, claves=()):
        escritos, ocultos = iter(textos), iter(claves)
        monkeypatch.setattr("builtins.input", lambda _="": next(escritos))
        monkeypatch.setattr(iniciar, "getpass", lambda _="": next(ocultos))

    return preparar


def test_primera_cuenta_insiste_hasta_que_es_valida(responder, con):
    responder(
        "Ana",
        "ana@prueba.pe",
        "Ana",
        "sin-arroba",
        "Ana",
        "ana@prueba.pe",
        claves=["clave-larga", "otra-clave", "clave-larga", "clave-larga", "clave-larga", "clave-larga"],
    )
    iniciar.primera_cuenta(proyecto)
    usuarios = bd.filas(con, "SELECT correo, rol FROM usuarios")
    assert usuarios == [{"correo": "ana@prueba.pe", "rol": proyecto.ROL_ADMIN}]
    # La segunda vez no pregunta nada.
    responder()
    iniciar.primera_cuenta(proyecto)


def test_menu(responder, monkeypatch):
    abiertos = []
    monkeypatch.setattr(iniciar, "abrir_configuracion", lambda: abiertos.append(1))
    responder("", "9", "3", "2")
    assert iniciar.elegir() == "2" and abiertos == [1]


def test_salta_los_puertos_ocupados(monkeypatch):
    with socket.socket() as ocupado:
        ocupado.bind(("127.0.0.1", 0))
        ocupado.listen()
        puerto = ocupado.getsockname()[1]
        monkeypatch.setattr(iniciar, "PUERTOS", range(puerto, puerto + 1))
        monkeypatch.setattr(iniciar, "_titulo", lambda _: "Otra aplicación")
        assert iniciar.buscar_puerto(proyecto.NOMBRE) == (None, None)
        monkeypatch.setattr(iniciar, "_titulo", lambda _: proyecto.NOMBRE)
        assert iniciar.buscar_puerto(proyecto.NOMBRE) == (puerto, None)
    assert iniciar.buscar_puerto(proyecto.NOMBRE) == (None, puerto)


def test_archivos_de_inicio():
    bat = (RAIZ / "Abrir en Windows.bat").read_bytes()
    mac = (RAIZ / "Abrir en Mac.command").read_bytes()
    # Con otros finales de línea o tildes, cada sistema puede leerlos mal.
    assert bat.isascii() and mac.isascii()
    assert b"\r" not in mac
    if os.name != "nt":
        assert bat.count(b"\n") == bat.count(b"\r\n")
        assert subprocess.run(["sh", "-n", RAIZ / "Abrir en Mac.command"]).returncode == 0
    assert subprocess.run([sys.executable, "-m", "py_compile", RAIZ / "iniciar.py"]).returncode == 0
