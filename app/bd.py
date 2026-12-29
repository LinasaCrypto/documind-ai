"""Acceso a SQLite: conexiones, transacciones y migraciones versionadas."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request

from app import config

MIGRACIONES = Path(__file__).parent / "migraciones"
FORMATO = "%Y-%m-%dT%H:%M:%SZ"


def ahora() -> str:
    """Fecha y hora actual en UTC. Todo se guarda en UTC y se muestra en la zona local."""
    return datetime.now(UTC).strftime(FORMATO)


def a_utc(fecha: datetime) -> str:
    return fecha.astimezone(UTC).strftime(FORMATO)


def de_utc(texto: str) -> datetime:
    return datetime.strptime(texto, FORMATO).replace(tzinfo=UTC)


def conectar() -> sqlite3.Connection:
    config.RUTA_BD.parent.mkdir(parents=True, exist_ok=True)
    # Cada petición usa su propia conexión, aunque FastAPI la atienda en varios hilos.
    con = sqlite3.connect(config.RUTA_BD, isolation_level=None, check_same_thread=False, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    return con


@contextmanager
def transaccion(escribir: bool = True) -> Iterator[sqlite3.Connection]:
    """Confirma los cambios si todo sale bien y los deshace ante cualquier error."""
    con = conectar()
    try:
        # IMMEDIATE reserva la escritura desde el inicio: dos peticiones simultáneas
        # no pueden leer el mismo estado y después pisarse.
        con.execute("BEGIN IMMEDIATE" if escribir else "BEGIN")
        yield con
        con.execute("COMMIT")
    except BaseException:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise
    finally:
        con.close()


def _por_peticion(request: Request) -> Iterator[sqlite3.Connection]:
    with transaccion(escribir=request.method not in {"GET", "HEAD"}) as con:
        yield con


# "function" confirma la transacción antes de enviar la respuesta al navegador.
BD = Annotated[sqlite3.Connection, Depends(_por_peticion, scope="function")]


def migrar() -> list[str]:
    """Aplica en orden los archivos SQL pendientes. Devuelve los que aplicó."""
    con = conectar()
    try:
        con.execute("CREATE TABLE IF NOT EXISTS migraciones (nombre TEXT PRIMARY KEY, fecha TEXT)")
        hechas = {f["nombre"] for f in con.execute("SELECT nombre FROM migraciones")}
        nuevas = [a for a in sorted(MIGRACIONES.glob("*.sql")) if a.name not in hechas]
        for archivo in nuevas:
            sql = archivo.read_text(encoding="utf-8")
            try:
                con.executescript(
                    f"BEGIN IMMEDIATE;\n{sql}\nINSERT INTO migraciones VALUES ('{archivo.name}', '{ahora()}');\nCOMMIT;"
                )
            except sqlite3.Error:
                if con.in_transaction:
                    con.execute("ROLLBACK")
                raise
        return [a.name for a in nuevas]
    finally:
        con.close()


def filas(con: sqlite3.Connection, sql: str, *valores) -> list[dict]:
    return [dict(f) for f in con.execute(sql, valores)]


def fila(con: sqlite3.Connection, sql: str, *valores) -> dict | None:
    encontrada = con.execute(sql, valores).fetchone()
    return dict(encontrada) if encontrada else None


def insertar(con: sqlite3.Connection, tabla: str, **datos) -> int:
    """Inserta una fila. Los nombres de tabla y columna vienen del código, nunca del usuario."""
    columnas, marcas = ", ".join(datos), ", ".join("?" * len(datos))
    sql = f"INSERT INTO {tabla} ({columnas}) VALUES ({marcas})"
    return con.execute(sql, tuple(datos.values())).lastrowid


def actualizar(con: sqlite3.Connection, tabla: str, id_: int, **datos) -> None:
    if datos:
        cambios = ", ".join(f"{c} = ?" for c in datos)
        con.execute(f"UPDATE {tabla} SET {cambios} WHERE id = ?", (*datos.values(), id_))


def auditar(con: sqlite3.Connection, usuario_id: int | None, accion: str, detalle: str = "") -> None:
    """Deja constancia de quién hizo qué. No escribas aquí claves ni contenido privado."""
    insertar(con, "auditoria", usuario_id=usuario_id, accion=accion, detalle=detalle, fecha=ahora())
