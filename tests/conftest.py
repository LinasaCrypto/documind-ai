"""Cada prueba usa una base de datos nueva y nunca sale a internet."""

import json
import os

for nombre in ("ANTHROPIC_API_KEY", "DATOS_DEMO", "COOKIE_SEGURA", "IDIOMA_OCR"):
    os.environ[nombre] = ""

import anthropic
import httpx2
import pytest
from fastapi.testclient import TestClient

from app import bd, config, cuentas, ia, seguridad
from app.main import app

CLAVE = "clave-de-prueba"


@pytest.fixture(autouse=True)
def base(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_BD", tmp_path / "prueba.db")
    seguridad.limite_acceso.reiniciar()
    cuentas.limite_registro.reiniciar()
    ia.limite.reiniciar()
    bd.migrar()


@pytest.fixture
def con():
    """Conexión directa para preparar o revisar datos."""
    conexion = bd.conectar()
    yield conexion
    conexion.close()


@pytest.fixture
def anonimo():
    return TestClient(app)


@pytest.fixture
def como(con):
    """como("admin") crea una cuenta con ese rol y devuelve un navegador con la sesión abierta."""

    def entrar(rol: str, correo: str | None = None) -> TestClient:
        correo = correo or f"{rol}@prueba.pe"
        nuevo = cuentas.crear_usuario(con, f"Cuenta {rol}", correo, CLAVE, rol)
        cliente = TestClient(app)
        assert cliente.post("/api/entrar", json={"correo": correo, "clave": CLAVE}).is_success
        cliente.usuario_id = nuevo
        return cliente

    return entrar


@pytest.fixture
def ia_simulada(monkeypatch):
    """Usa el SDK real contra un servidor falso. Devuelve las peticiones recibidas."""

    def preparar(respuesta, estado=200, motivo="end_turn"):
        recibidas = []

        def servidor(peticion):
            recibidas.append(json.loads(peticion.content))
            return httpx2.Response(
                estado,
                json={
                    "id": "msg_1",
                    "type": "message",
                    "role": "assistant",
                    "model": "m",
                    "content": [{"type": "text", "text": json.dumps(respuesta)}],
                    "stop_reason": motivo,
                    "stop_sequence": None,
                    "usage": {"input_tokens": 1, "output_tokens": 1},
                },
            )

        falso = anthropic.Anthropic(
            api_key="prueba",
            max_retries=0,
            http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(servidor)),
        )
        monkeypatch.setattr(ia, "CLAVE", "prueba")
        monkeypatch.setattr(ia, "crear_cliente", lambda: falso)
        ia.limite.reiniciar()
        return recibidas

    return preparar
