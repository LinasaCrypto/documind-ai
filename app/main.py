"""Rutas de DocuMind."""

import json
from collections import OrderedDict
from threading import Lock
from typing import Annotated

from fastapi import APIRouter, Response, UploadFile
from pydantic import BaseModel, StringConstraints

from app import bd, ia, lectura, respuestas
from app.buscador import Indice
from app.errores import Fallo, no_existe
from app.seguridad import Limite, con_rol
from app.servidor import crear_app

api = APIRouter(prefix="/api")
Lector = Annotated[dict, con_rol("lector")]
MAX_DOCUMENTOS = 20
MAX_FRAGMENTOS = 4000
limite_cargas = Limite(20, 3600)
_indices: OrderedDict[tuple, Indice] = OrderedDict()
_candado = Lock()


class Pregunta(BaseModel):
    pregunta: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
    documento_id: int | None = None


def _documento(con, id_: int, usuario: dict) -> dict:
    d = bd.fila(
        con,
        """SELECT id, nombre, paginas, paginas_ocr, paginas_vacias, resumen, creado FROM documentos
           WHERE id = ? AND usuario_id = ?""",
        id_,
        usuario["id"],
    )
    if not d:
        raise no_existe("El documento")
    return d


def _fragmentos(con, usuario: dict, documento_id: int | None) -> list[dict]:
    filtro, valor = ("d.id = ?", documento_id) if documento_id else ("1 = ?", 1)
    return bd.filas(
        con,
        f"""SELECT f.id, f.pagina, f.texto, d.id AS documento_id, d.nombre AS documento FROM fragmentos f
            JOIN documentos d ON d.id = f.documento_id WHERE d.usuario_id = ? AND {filtro} ORDER BY f.id""",
        usuario["id"],
        valor,
    )


def _indice(fragmentos: list[dict]) -> Indice:
    """Guarda en memoria los últimos índices: construir uno grande tarda cerca de un segundo."""
    clave = tuple(sorted({f["documento_id"] for f in fragmentos}))
    with _candado:
        if clave in _indices:
            _indices.move_to_end(clave)
            return _indices[clave]
    nuevo = Indice([f["texto"] for f in fragmentos])
    with _candado:
        _indices[clave] = nuevo
        while len(_indices) > 8:
            _indices.popitem(last=False)
    return nuevo


def _olvidar(documento_id: int) -> None:
    with _candado:
        for clave in [c for c in _indices if documento_id in c]:
            del _indices[clave]


@api.get("/documentos")
def listar(usuario: Lector, con: bd.BD) -> dict:
    return {
        "documentos": bd.filas(
            con,
            """SELECT id, nombre, paginas, paginas_ocr, paginas_vacias, creado FROM documentos
               WHERE usuario_id = ? ORDER BY id DESC""",
            usuario["id"],
        ),
        "ia": ia.disponible(),
        "ocr": lectura.ocr_disponible(),
    }


@api.post("/documentos", status_code=201)
def subir(archivo: UploadFile, usuario: Lector) -> dict:
    limite_cargas.registrar(str(usuario["id"]))
    datos = archivo.file.read(lectura.MAX_BYTES + 1)
    # Leer puede tardar: se hace antes de abrir la base para no bloquear a nadie.
    leido = lectura.leer(datos)
    fragmentos = lectura.dividir(leido["paginas"])
    nombre = "".join(c for c in archivo.filename or "" if c.isprintable() and c not in '/\\<>"')[-120:].strip()
    with bd.transaccion() as con:
        uso = bd.fila(
            con,
            """SELECT COUNT(DISTINCT d.id) AS documentos, COUNT(f.id) AS fragmentos FROM documentos d
               LEFT JOIN fragmentos f ON f.documento_id = d.id WHERE d.usuario_id = ?""",
            usuario["id"],
        )
        if uso["documentos"] >= MAX_DOCUMENTOS or uso["fragmentos"] + len(fragmentos) > MAX_FRAGMENTOS:
            raise Fallo("Llegaste al límite de tu biblioteca. Borra algún documento.", 409)
        id_ = bd.insertar(
            con,
            "documentos",
            usuario_id=usuario["id"],
            nombre=nombre or "documento.pdf",
            datos=datos,
            paginas=len(leido["paginas"]),
            paginas_ocr=leido["ocr"],
            paginas_vacias=leido["vacias"],
            creado=bd.ahora(),
        )
        con.executemany(
            "INSERT INTO fragmentos (documento_id, pagina, texto) VALUES (?, ?, ?)",
            [(id_, f["pagina"], f["texto"]) for f in fragmentos],
        )
    return {"id": id_}


@api.get("/documentos/{id_}")
def ver(id_: int, usuario: Lector, con: bd.BD) -> dict:
    d = _documento(con, id_, usuario)
    return d | {"resumen": json.loads(d["resumen"]) if d["resumen"] else None}


@api.get("/documentos/{id_}/archivo")
def descargar(id_: int, usuario: Lector, con: bd.BD) -> Response:
    _documento(con, id_, usuario)
    datos = bd.fila(con, "SELECT datos FROM documentos WHERE id = ?", id_)["datos"]
    # Un PDF puede traer código: se descarga, no se abre dentro de la aplicación.
    return Response(
        datos,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="documento-{id_}.pdf"'},
    )


@api.delete("/documentos/{id_}", status_code=204)
def borrar(id_: int, usuario: Lector, con: bd.BD) -> None:
    _documento(con, id_, usuario)
    # Las respuestas dadas sobre toda la biblioteca pueden citarlo: también se borran.
    con.execute("DELETE FROM consultas WHERE usuario_id = ? AND documento_id IS NULL", (usuario["id"],))
    con.execute("DELETE FROM documentos WHERE id = ?", (id_,))
    _olvidar(id_)


@api.post("/documentos/{id_}/resumen")
def resumir(id_: int, usuario: Lector) -> dict:
    with bd.transaccion(escribir=False) as con:
        documento = _documento(con, id_, usuario)
        fragmentos = _fragmentos(con, usuario, id_)
    resumen = respuestas.resumir(usuario["id"], fragmentos, documento["paginas"])
    with bd.transaccion() as con:
        bd.actualizar(con, "documentos", id_, resumen=json.dumps(resumen, ensure_ascii=False))
    return resumen


@api.post("/preguntas", status_code=201)
def preguntar(datos: Pregunta, usuario: Lector) -> dict:
    with bd.transaccion(escribir=False) as con:
        if datos.documento_id:
            _documento(con, datos.documento_id, usuario)
        fragmentos = _fragmentos(con, usuario, datos.documento_id)
    if not fragmentos:
        raise Fallo("Sube primero un documento.", 409)
    mejores = [fragmentos[i] for i in _indice(fragmentos).buscar(respuestas.ampliar(usuario["id"], datos.pregunta))]
    pasajes = [{c: f[c] for c in ("documento", "pagina", "texto")} for f in mejores]
    respuesta = respuestas.responder(usuario["id"], datos.pregunta, pasajes)
    with bd.transaccion() as con:
        id_ = bd.insertar(
            con,
            "consultas",
            usuario_id=usuario["id"],
            documento_id=datos.documento_id,
            pregunta=datos.pregunta,
            respuesta=json.dumps(respuesta, ensure_ascii=False),
            fecha=bd.ahora(),
        )
    return {"id": id_, "pregunta": datos.pregunta} | respuesta


@api.get("/preguntas")
def historial(usuario: Lector, con: bd.BD) -> list[dict]:
    lista = bd.filas(
        con,
        """SELECT c.id, c.pregunta, c.respuesta, c.fecha, d.nombre AS documento FROM consultas c
           LEFT JOIN documentos d ON d.id = c.documento_id WHERE c.usuario_id = ? ORDER BY c.id DESC LIMIT 50""",
        usuario["id"],
    )
    return [{**json.loads(c.pop("respuesta")), **c} for c in lista]


@api.delete("/preguntas", status_code=204)
def borrar_historial(usuario: Lector, con: bd.BD) -> None:
    con.execute("DELETE FROM consultas WHERE usuario_id = ?", (usuario["id"],))


app = crear_app(api)
