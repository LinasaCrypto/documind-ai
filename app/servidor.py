"""Partes del servidor que no dependen de lo que hace la aplicación."""

import logging
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import bd, config, cuentas, proyecto
from app.errores import Fallo
from app.seguridad import COOKIE

ESTATICOS = Path(__file__).parent / "static"
registro = logging.getLogger("uvicorn.error")
CSP = (
    "default-src 'self'; img-src 'self' data: blob:{imagenes}; object-src 'none'; "
    "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)
MENSAJES = {
    "missing": "es obligatorio",
    "string_too_short": "es demasiado corto",
    "string_too_long": "es demasiado largo",
    "string_pattern_mismatch": "no tiene un formato válido",
    "greater_than": "debe ser mayor",
    "greater_than_equal": "es demasiado bajo",
    "less_than_equal": "es demasiado alto",
    "too_short": "necesita más elementos",
    "too_long": "tiene demasiados elementos",
}


def preparar_datos() -> None:
    """Deja la base lista: migraciones y, si se pidió, cuentas y datos ficticios."""
    bd.migrar()
    if not config.DATOS_DEMO:
        return
    with bd.transaccion() as con:
        if bd.fila(con, "SELECT 1 FROM usuarios"):
            return
        ids = {
            correo: cuentas.crear_usuario(con, nombre, correo, cuentas.CLAVE_DEMO, rol)
            for nombre, correo, rol in proyecto.CUENTAS_DEMO
        }
        proyecto.sembrar(con, ids)


def crear_app(*rutas, al_iniciar=None, imagenes_de: str = "") -> FastAPI:
    """`imagenes_de` permite cargar imágenes de otro servidor, como las de un mapa."""
    csp = CSP.format(imagenes=f" {imagenes_de}" if imagenes_de else "")

    @asynccontextmanager
    async def ciclo(app: FastAPI):
        preparar_datos()
        if al_iniciar:
            async with al_iniciar():
                yield
        else:
            yield

    app = FastAPI(title=proyecto.NOMBRE, description=proyecto.LEMA, version="1.1.0", lifespan=ciclo)
    app.mount("/static", StaticFiles(directory=ESTATICOS), name="static")

    @app.middleware("http")
    async def proteger(request: Request, seguir):
        # Una página ajena no puede usar la sesión abierta en el navegador (CSRF).
        origen = request.headers.get("origin")
        if (
            origen
            and COOKIE in request.cookies
            and request.method not in {"GET", "HEAD", "OPTIONS"}
            and urlsplit(origen).netloc != request.headers.get("host")
        ):
            return JSONResponse({"detail": "Petición rechazada por su origen."}, status_code=403)
        respuesta = await seguir(request)
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        respuesta.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.url.path not in {"/docs", "/redoc"}:
            respuesta.headers.setdefault("Content-Security-Policy", csp)
        if request.url.path.startswith("/api"):
            respuesta.headers.setdefault("Cache-Control", "no-store")
        else:
            respuesta.headers.setdefault("Cache-Control", "no-cache")
        return respuesta

    @app.exception_handler(Fallo)
    def fallo(_: Request, error: Fallo) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=error.codigo)

    @app.exception_handler(RequestValidationError)
    def datos_invalidos(_: Request, error: RequestValidationError) -> JSONResponse:
        primero = error.errors()[0]
        campo = next((str(p) for p in reversed(primero["loc"]) if isinstance(p, str)), "dato")
        if primero["type"] == "value_error":
            detalle = str(primero["ctx"]["error"])
        else:
            motivo = MENSAJES.get(primero["type"], "no es válido")
            detalle = f"El campo «{campo.replace('_', ' ')}» {motivo}."
        return JSONResponse({"detail": detalle}, status_code=422)

    @app.exception_handler(OverflowError)
    def fuera_de_rango(_: Request, error: OverflowError) -> JSONResponse:
        # Un número que no cabe en SQLite o una fecha imposible son errores de quien llama, no del servidor.
        return JSONResponse({"detail": "Hay un número o una fecha fuera de rango."}, status_code=422)

    @app.exception_handler(sqlite3.IntegrityError)
    def dato_en_conflicto(_: Request, error: sqlite3.IntegrityError) -> JSONResponse:
        # Última barrera: la base rechazó el cambio y la transacción ya se deshizo.
        registro.warning("La base rechazó un cambio: %s", error)
        detalle = "El cambio choca con otro dato o usa algo que ya no existe. Actualiza la página."
        return JSONResponse({"detail": detalle}, status_code=409)

    @app.exception_handler(Exception)
    def inesperado(_: Request, error: Exception) -> JSONResponse:
        registro.exception("Error inesperado", exc_info=error)
        return JSONResponse({"detail": "Algo falló en el servidor."}, status_code=500)

    @app.get("/", include_in_schema=False)
    def inicio() -> FileResponse:
        return FileResponse(ESTATICOS / "index.html")

    @app.get("/api/salud", tags=["Sistema"])
    def salud() -> dict:
        return {"estado": "ok"}

    app.include_router(cuentas.rutas)
    for grupo in rutas:
        app.include_router(grupo)
    return app
