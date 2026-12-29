"""Rutas de acceso y administración de cuentas."""

import sys
from typing import Annotated

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field, StringConstraints

from app import bd, config, proyecto
from app.errores import Fallo, no_existe
from app.seguridad import (
    COOKIE,
    Limite,
    Usuario,
    Visitante,
    abrir_sesion,
    cifrar_clave,
    clave_correcta,
    con_rol,
    entrar,
    ip,
    limite_acceso,
    salir,
)

rutas = APIRouter(prefix="/api", tags=["Cuentas"])
limite_registro = Limite(10, 3600)
CLAVE_DEMO = "demo-1234"

Correo = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
Nombre = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
Clave = Annotated[str, Field(min_length=8, max_length=128)]
Admin = Annotated[dict, con_rol(proyecto.ROL_ADMIN)]


class Acceso(BaseModel):
    correo: str = Field(max_length=120)
    clave: str = Field(max_length=128)


class Registro(BaseModel):
    nombre: Nombre
    correo: Correo
    clave: Clave


class CuentaNueva(Registro):
    rol: str


class CambioCuenta(BaseModel):
    rol: str | None = None
    activo: bool | None = None


class ClavePropia(BaseModel):
    actual: str = Field(max_length=128)
    nueva: Clave


class ClaveNueva(BaseModel):
    clave: Clave


class Baja(BaseModel):
    clave: str = Field(max_length=128)


def publico(usuario: dict | None) -> dict | None:
    return usuario and {c: usuario[c] for c in ("id", "nombre", "correo", "rol")}


def crear_usuario(con, nombre: str, correo: str, clave: str, rol: str) -> int:
    if rol not in proyecto.ROLES:
        raise Fallo("Ese rol no existe.")
    if bd.fila(con, "SELECT 1 FROM usuarios WHERE correo = ?", correo):
        raise Fallo("Ya hay una cuenta con ese correo.", 409)
    return bd.insertar(
        con,
        "usuarios",
        nombre=nombre,
        correo=correo,
        clave_hash=cifrar_clave(clave),
        rol=rol,
        creado=bd.ahora(),
    )


def poner_clave(con, usuario_id: int, clave: str) -> None:
    """Cambia la contraseña y cierra todas las sesiones de esa cuenta."""
    bd.actualizar(con, "usuarios", usuario_id, clave_hash=cifrar_clave(clave))
    con.execute("DELETE FROM sesiones WHERE usuario_id = ?", (usuario_id,))


@rutas.get("/sesion")
def ver_sesion(usuario: Visitante) -> dict:
    """Datos que la página necesita al abrirse."""
    return {
        "usuario": publico(usuario),
        "nombre": proyecto.NOMBRE,
        "lema": proyecto.LEMA,
        "roles": proyecto.ROLES,
        "rol_admin": proyecto.ROL_ADMIN,
        "registro": bool(proyecto.ROL_REGISTRO),
        "zona": str(config.ZONA),
        "avisos": proyecto.avisos(),
        "cuentas_demo": [
            {"correo": c, "clave": CLAVE_DEMO, "rol": proyecto.ROLES[r]} for _, c, r in proyecto.CUENTAS_DEMO
        ]
        if config.DATOS_DEMO
        else [],
    }


@rutas.post("/entrar")
def iniciar_sesion(datos: Acceso, request: Request, respuesta: Response, con: bd.BD) -> dict:
    return publico(entrar(con, request, respuesta, datos.correo.strip(), datos.clave))


@rutas.post("/salir", status_code=204)
def cerrar_sesion(request: Request, respuesta: Response, con: bd.BD) -> None:
    salir(con, request, respuesta)


@rutas.post("/registro", status_code=201)
def registrarse(datos: Registro, request: Request, respuesta: Response, con: bd.BD) -> dict:
    if not proyecto.ROL_REGISTRO:
        raise Fallo("El registro está cerrado. Pide una cuenta a la administración.", 403)
    limite_registro.registrar(ip(request))
    nuevo = crear_usuario(con, datos.nombre, datos.correo, datos.clave, proyecto.ROL_REGISTRO)
    abrir_sesion(con, respuesta, nuevo)
    return publico(bd.fila(con, "SELECT * FROM usuarios WHERE id = ?", nuevo))


@rutas.post("/cuenta/clave", status_code=204)
def cambiar_clave(datos: ClavePropia, usuario: Usuario, respuesta: Response, con: bd.BD) -> None:
    """Cambia la contraseña propia. Las sesiones abiertas en otros equipos se cierran."""
    llave = f"clave|{usuario['id']}"
    limite_acceso.registrar(llave)
    guardada = bd.fila(con, "SELECT clave_hash FROM usuarios WHERE id = ?", usuario["id"])
    if not clave_correcta(datos.actual, guardada["clave_hash"]):
        raise Fallo("La contraseña actual no es correcta.", 403)
    limite_acceso.olvidar(llave)
    poner_clave(con, usuario["id"], datos.nueva)
    abrir_sesion(con, respuesta, usuario["id"])
    bd.auditar(con, usuario["id"], "cambiar_clave", f"cuenta {usuario['id']}")


@rutas.post("/cuenta/eliminar", status_code=204)
def eliminar_cuenta(datos: Baja, usuario: Usuario, respuesta: Response, con: bd.BD) -> None:
    """Borra la cuenta propia y, en cascada, sus datos."""
    if usuario["rol"] != proyecto.ROL_REGISTRO:
        raise Fallo("Pide a la administración que desactive tu cuenta.", 403)
    guardada = bd.fila(con, "SELECT clave_hash FROM usuarios WHERE id = ?", usuario["id"])
    if not clave_correcta(datos.clave, guardada["clave_hash"]):
        raise Fallo("La contraseña no es correcta.", 403)
    con.execute("DELETE FROM usuarios WHERE id = ?", (usuario["id"],))
    respuesta.delete_cookie(COOKIE)


@rutas.get("/usuarios")
def listar_usuarios(_: Admin, con: bd.BD) -> list[dict]:
    return bd.filas(con, "SELECT id, nombre, correo, rol, activo FROM usuarios ORDER BY nombre")


@rutas.post("/usuarios", status_code=201)
def crear_cuenta(datos: CuentaNueva, admin: Admin, con: bd.BD) -> dict:
    nuevo = crear_usuario(con, datos.nombre, datos.correo, datos.clave, datos.rol)
    bd.auditar(con, admin["id"], "crear_cuenta", f"cuenta {nuevo}, rol {datos.rol}")
    return {"id": nuevo}


@rutas.patch("/usuarios/{usuario_id}")
def cambiar_cuenta(usuario_id: int, datos: CambioCuenta, admin: Admin, con: bd.BD) -> dict:
    if usuario_id == admin["id"]:
        raise Fallo("No puedes cambiar tu propia cuenta.", 409)
    if not bd.fila(con, "SELECT 1 FROM usuarios WHERE id = ?", usuario_id):
        raise no_existe("La cuenta")
    if datos.rol is not None and datos.rol not in proyecto.ROLES:
        raise Fallo("Ese rol no existe.")
    cambios = datos.model_dump(exclude_none=True)
    bd.actualizar(con, "usuarios", usuario_id, **cambios)
    if datos.activo is False:
        con.execute("DELETE FROM sesiones WHERE usuario_id = ?", (usuario_id,))
    bd.auditar(con, admin["id"], "cambiar_cuenta", f"cuenta {usuario_id}: {', '.join(cambios)}")
    return {"id": usuario_id}


@rutas.put("/usuarios/{usuario_id}/clave", status_code=204)
def restablecer_clave(usuario_id: int, datos: ClaveNueva, admin: Admin, con: bd.BD) -> None:
    """Para quien olvidó su contraseña. Solo donde la administración crea las cuentas."""
    if proyecto.ROL_REGISTRO:
        # Aquí cada persona abre su cuenta: la administración no debe poder entrar en ella.
        raise Fallo("En esta aplicación cada persona cuida su propia contraseña.", 403)
    if usuario_id == admin["id"]:
        raise Fallo("Cambia tu propia contraseña desde «Tu cuenta».", 409)
    if not bd.fila(con, "SELECT 1 FROM usuarios WHERE id = ?", usuario_id):
        raise no_existe("La cuenta")
    poner_clave(con, usuario_id, datos.clave)
    bd.auditar(con, admin["id"], "restablecer_clave", f"cuenta {usuario_id}")


@rutas.get("/auditoria")
def ver_auditoria(_: Admin, con: bd.BD) -> list[dict]:
    return bd.filas(
        con,
        """SELECT a.fecha, a.accion, a.detalle, COALESCE(u.nombre, 'Sistema') AS usuario
           FROM auditoria a LEFT JOIN usuarios u ON u.id = a.usuario_id
           ORDER BY a.id DESC LIMIT 200""",
    )


def principal() -> None:
    """Uso, en la carpeta del proyecto:

    python -m app.cuentas "Nombre" correo@ejemplo.com     crea una cuenta de administración
    python -m app.cuentas --clave correo@ejemplo.com      cambia la contraseña de una cuenta
    """
    from getpass import getpass

    if len(sys.argv) != 3:
        raise SystemExit(principal.__doc__)
    clave = getpass("Contraseña (mínimo 8 caracteres): ")
    if len(clave) < 8:
        raise SystemExit("La contraseña es muy corta.")
    bd.migrar()
    try:
        with bd.transaccion() as con:
            if sys.argv[1] == "--clave":
                cuenta = bd.fila(con, "SELECT id FROM usuarios WHERE correo = ?", sys.argv[2])
                if not cuenta:
                    raise no_existe("La cuenta")
                poner_clave(con, cuenta["id"], clave)
            else:
                crear_usuario(con, sys.argv[1], sys.argv[2], clave, proyecto.ROL_ADMIN)
    except Fallo as error:
        raise SystemExit(str(error)) from error
    print("Contraseña cambiada." if sys.argv[1] == "--clave" else "Cuenta creada.")


if __name__ == "__main__":
    principal()
