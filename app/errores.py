"""Errores con un mensaje que se puede mostrar al usuario."""


class Fallo(Exception):
    def __init__(self, mensaje: str, codigo: int = 422) -> None:
        super().__init__(mensaje)
        self.codigo = codigo


def no_existe(que: str = "El registro") -> Fallo:
    return Fallo(f"{que} no existe.", 404)
