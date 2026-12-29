"""Comparación de textos en español sin importar tildes, mayúsculas ni plurales sencillos."""

import re
import unicodedata

VACIAS = set(
    "a al algo ante como con cual cuales cuando de del desde donde e el ella en entre era es esa ese "
    "eso esta este esto fue ha hay la las le les lo los mas me mi muy no nos o para pero por porque que "
    "quien se ser si sin sobre son su sus te tiene tienen tu un una uno unos y ya".split()
)


def normalizar(texto: str) -> str:
    descompuesto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in descompuesto if not unicodedata.combining(c)).strip()


def raiz(palabra: str) -> str:
    """Iguala plurales: «pagos» con «pago», «meses» con «mes»."""
    if len(palabra) > 4 and palabra.endswith("es"):
        return palabra[:-2]
    if len(palabra) > 3 and palabra[-1] in "se":
        return palabra[:-1]
    return palabra


def palabras(texto: str) -> list[str]:
    encontradas = re.findall(r"[a-z0-9]+", normalizar(texto))
    return [raiz(p) for p in encontradas if p not in VACIAS]
