"""Única puerta de salida hacia la API de Claude."""

import logging
from functools import lru_cache
from typing import TypeVar

import anthropic
from pydantic import BaseModel, ValidationError

from app import config
from app.errores import Fallo
from app.seguridad import Limite

registro = logging.getLogger("uvicorn.error")
CLAVE = config.texto("ANTHROPIC_API_KEY")
MODELO = config.texto("MODELO", "claude-opus-5-6")
# Evita que una sola cuenta agote el saldo de la clave.
limite = Limite(int(config.texto("CONSULTAS_IA_POR_HORA", "40")), 3600)
Estructura = TypeVar("Estructura", bound=BaseModel)


def disponible() -> bool:
    return bool(CLAVE)


@lru_cache
def crear_cliente() -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=CLAVE, timeout=120)


def generar(
    usuario_id: int,
    instrucciones: str,
    contenido: str,
    estructura: type[Estructura],
    esfuerzo: str = "low",
) -> Estructura:
    """Pide una respuesta que cumpla exactamente la estructura indicada."""
    limite.registrar(str(usuario_id))
    try:
        respuesta = crear_cliente().messages.parse(
            model=MODELO,
            max_tokens=16000,
            output_config={"effort": esfuerzo},
            system=instrucciones,
            messages=[{"role": "user", "content": contenido}],
            output_format=estructura,
        )
    except anthropic.APIError as error:
        registro.error("Fallo de la API de IA: %s", type(error).__name__)
        raise Fallo(_explicar(error), 502) from error
    except (ValidationError, ValueError) as error:
        raise Fallo("La IA devolvió una respuesta incompleta. Intenta de nuevo.", 502) from error
    if respuesta.stop_reason == "refusal":
        raise Fallo("La IA no puede trabajar con ese contenido.", 502)
    if respuesta.stop_reason != "end_turn" or respuesta.parsed_output is None:
        raise Fallo("La IA no pudo completar la respuesta. Intenta de nuevo.", 502)
    return respuesta.parsed_output


def _explicar(error: anthropic.APIError) -> str:
    if isinstance(error, anthropic.AuthenticationError):
        return "La clave de la API no es válida. Revisa el archivo .env."
    if isinstance(error, anthropic.PermissionDeniedError):
        return "La clave no tiene permiso para usar este modelo."
    if isinstance(error, anthropic.NotFoundError):
        return "El modelo configurado no existe. Revisa MODELO en .env."
    if isinstance(error, anthropic.RateLimitError):
        return "La IA recibió demasiadas consultas. Intenta en un momento."
    if isinstance(error, anthropic.BadRequestError):
        return "La IA rechazó la consulta. Revisa el saldo de tu cuenta y el modelo."
    if isinstance(error, anthropic.APIConnectionError):
        return "No se pudo conectar con la IA. Revisa tu conexión a internet."
    return "La IA no está disponible en este momento. Intenta más tarde."
