"""Datos propios de este proyecto: nombre, roles y ejemplo de demostración."""

import json
from pathlib import Path

from app import bd, ia, lectura, respuestas

NOMBRE = "DocuMind"
LEMA = "Pregunta a tus PDF y comprueba cada respuesta."
ROLES = {"admin": "Administración", "lector": "Lectura"}
ROL_ADMIN = "admin"
ROL_REGISTRO = "lector"
CUENTAS_DEMO = [("Rosa Administradora", "admin@demo.pe", "admin"), ("Leo Lector", "lector@demo.pe", "lector")]


def avisos() -> list[str]:
    if ia.disponible():
        return []
    return ["Modo sin IA: verás los pasajes más parecidos a tu pregunta, no una respuesta redactada."]


def sembrar(con, ids: dict[str, int]) -> None:
    datos = (Path(__file__).parent / "demo" / "reglamento.pdf").read_bytes()
    leido = lectura.leer(datos)
    fragmentos = lectura.dividir(leido["paginas"])
    nombre = "Reglamento ficticio.pdf"
    id_ = bd.insertar(
        con,
        "documentos",
        usuario_id=ids["lector@demo.pe"],
        nombre=nombre,
        datos=datos,
        paginas=len(leido["paginas"]),
        creado=bd.ahora(),
    )
    for f in fragmentos:
        bd.insertar(con, "fragmentos", documento_id=id_, **f)
    from app.buscador import Indice

    pregunta = "¿Cuántos libros me puedo llevar?"
    pasajes = [
        {"documento": nombre, **fragmentos[i]} for i in Indice([f["texto"] for f in fragmentos]).buscar(pregunta)
    ]
    # El ejemplo guardado muestra el modo sin IA: no simula una respuesta redactada.
    ejemplo = {"origen": "busqueda", "suficiente": True, "afirmaciones": [], "falta": "", "pasajes": pasajes[:3]}
    bd.insertar(
        con,
        "consultas",
        usuario_id=ids["lector@demo.pe"],
        documento_id=id_,
        pregunta=pregunta,
        respuesta=json.dumps(ejemplo, ensure_ascii=False),
        fecha=bd.ahora(),
    )
    if not ia.disponible():
        resumen = respuestas.resumir(ids["lector@demo.pe"], fragmentos, len(leido["paginas"]))
        bd.actualizar(con, "documentos", id_, resumen=json.dumps(resumen, ensure_ascii=False))
