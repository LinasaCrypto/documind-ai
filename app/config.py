"""Configuración leída del archivo .env o de las variables de entorno."""

import os
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()


def texto(nombre: str, defecto: str = "") -> str:
    return os.getenv(nombre, "").strip() or defecto


def activo(nombre: str) -> bool:
    return texto(nombre).lower() in {"1", "true", "si", "sí"}


RUTA_BD = Path(texto("RUTA_BD", "datos/app.db"))
ZONA = ZoneInfo(texto("ZONA_HORARIA", "America/Lima"))
# Crea cuentas y datos ficticios al arrancar. Debe estar apagado en producción.
DATOS_DEMO = activo("DATOS_DEMO")
# Actívalo cuando la aplicación se sirva por HTTPS.
COOKIE_SEGURA = activo("COOKIE_SEGURA")
HORAS_SESION = int(texto("HORAS_SESION", "12"))
