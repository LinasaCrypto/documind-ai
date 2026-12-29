"""Contraseñas, sesiones, roles y límite de intentos."""

import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, Request, Response

from app import bd, config
from app.errores import Fallo

COOKIE = "sesion_documind_ai"
_SCRYPT = {"n": 2**14, "r": 8, "p": 1}


def cifrar_clave(clave: str) -> str:
    sal = secrets.token_bytes(16)
    return f"{sal.hex()}${hashlib.scrypt(clave.encode(), salt=sal, **_SCRYPT).hex()}"


def clave_correcta(clave: str, guardada: str) -> bool:
    sal, esperado = guardada.split("$")
    obtenido = hashlib.scrypt(clave.encode(), salt=bytes.fromhex(sal), **_SCRYPT)
    return hmac.compare_digest(obtenido.hex(), esperado)


# Se compara contra esta clave si el correo no existe, para que la respuesta tarde
# lo mismo y nadie pueda averiguar qué correos están registrados.
_SENUELO = cifrar_clave(secrets.token_hex(8))


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Limite:
    """Máximo de intentos por ventana de tiempo. En memoria: sirve para un solo proceso."""

    def __init__(self, maximo: int, segundos: int) -> None:
        self.maximo, self.segundos = maximo, segundos
        self._intentos: dict[str, deque[float]] = defaultdict(deque)

    def registrar(self, clave: str) -> None:
        ahora = time.monotonic()
        if len(self._intentos) > 5000:
            self._intentos = defaultdict(
                deque, {c: i for c, i in self._intentos.items() if ahora - i[-1] < self.segundos}
            )
        intentos = self._intentos[clave]
        while intentos and ahora - intentos[0] > self.segundos:
            intentos.popleft()
        if len(intentos) >= self.maximo:
            raise Fallo("Demasiados intentos seguidos. Espera unos minutos.", 429)
        intentos.append(ahora)

    def olvidar(self, clave: str) -> None:
        self._intentos.pop(clave, None)

    def reiniciar(self) -> None:
        self._intentos.clear()


limite_acceso = Limite(8, 300)


def ip(request: Request) -> str:
    return request.client.host if request.client else "desconocida"


def abrir_sesion(con, respuesta: Response, usuario_id: int) -> None:
    token = secrets.token_urlsafe(32)
    expira = datetime.now(UTC) + timedelta(hours=config.HORAS_SESION)
    con.execute("DELETE FROM sesiones WHERE expira < ?", (bd.ahora(),))
    bd.insertar(con, "sesiones", token_hash=_hash(token), usuario_id=usuario_id, expira=bd.a_utc(expira))
    respuesta.set_cookie(
        COOKIE,
        token,
        max_age=config.HORAS_SESION * 3600,
        httponly=True,
        samesite="lax",
        secure=config.COOKIE_SEGURA,
    )


def entrar(con, request: Request, respuesta: Response, correo: str, clave: str) -> dict:
    llave = f"{ip(request)}|{correo.lower()}"
    limite_acceso.registrar(llave)
    usuario = bd.fila(con, "SELECT * FROM usuarios WHERE correo = ? AND activo = 1", correo)
    correcta = clave_correcta(clave, usuario["clave_hash"] if usuario else _SENUELO)
    if not usuario or not correcta:
        raise Fallo("El correo o la contraseña no son correctos.", 401)
    limite_acceso.olvidar(llave)
    abrir_sesion(con, respuesta, usuario["id"])
    return usuario


def salir(con, request: Request, respuesta: Response) -> None:
    con.execute("DELETE FROM sesiones WHERE token_hash = ?", (_hash(request.cookies.get(COOKIE, "")),))
    respuesta.delete_cookie(COOKIE)


def usuario_opcional(request: Request) -> dict | None:
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    # Lectura aparte y breve: así una ruta que espera a un servicio externo no bloquea la base.
    with bd.transaccion(escribir=False) as con:
        return bd.fila(
            con,
            """SELECT u.id, u.nombre, u.correo, u.rol FROM sesiones s
               JOIN usuarios u ON u.id = s.usuario_id
               WHERE s.token_hash = ? AND s.expira > ? AND u.activo = 1""",
            _hash(token),
            bd.ahora(),
        )


Visitante = Annotated[dict | None, Depends(usuario_opcional)]


def usuario_actual(usuario: Visitante) -> dict:
    if not usuario:
        raise Fallo("Inicia sesión para continuar.", 401)
    return usuario


Usuario = Annotated[dict, Depends(usuario_actual)]


def con_rol(*roles: str):
    """Dependencia que solo deja pasar a los roles indicados."""

    def revisar(usuario: Usuario) -> dict:
        if usuario["rol"] not in roles:
            raise Fallo("Tu cuenta no tiene permiso para hacer esto.", 403)
        return usuario

    return Depends(revisar)
