"""Búsqueda de fragmentos por partes de palabra, calculada en el propio servidor.

Cada palabra se divide en trozos de cuatro letras: «inscribirse» e «inscripción» comparten «_ins»
e «insc», así que se encuentran aunque no sean iguales. Cada trozo pesa más cuanto más raro es en
los documentos (TF-IDF) y los fragmentos se ordenan por la similitud del coseno.

No entiende sinónimos: «gato» no encuentra «mascota». Para eso, con la IA activada, la pregunta se
amplía antes con palabras equivalentes.
"""

import math
import re
from collections import Counter, defaultdict

import numpy as np

from app.texto import VACIAS, normalizar

TROZO = 4
MINIMO = 0.02


def trozos(texto: str) -> Counter:
    cuenta: Counter = Counter()
    for palabra in re.findall(r"[a-z0-9]+", normalizar(texto)):
        if palabra not in VACIAS:
            marcada = f"_{palabra}_"
            cuenta.update(marcada[i : i + TROZO] for i in range(max(1, len(marcada) - TROZO + 1)))
    return cuenta


class Indice:
    """Índice invertido: para cada trozo, en qué fragmentos está y con qué peso."""

    def __init__(self, textos: list[str]) -> None:
        self.total = len(textos)
        cuentas = [trozos(t) for t in textos]
        frecuencia = Counter(t for c in cuentas for t in c)
        self.rareza = {t: math.log(1 + (self.total - f + 0.5) / (f + 0.5)) for t, f in frecuencia.items()}
        self.pesos = [self._pesar(c) for c in cuentas]
        listas = defaultdict(lambda: ([], []))
        for i, pesos in enumerate(self.pesos):
            for t, peso in pesos.items():
                listas[t][0].append(i)
                listas[t][1].append(peso)
        self.invertido = {t: (np.array(i), np.array(p, dtype=np.float32)) for t, (i, p) in listas.items()}

    def _pesar(self, cuenta: Counter) -> dict[str, float]:
        pesos = {t: (1 + math.log(n)) * self.rareza[t] for t, n in cuenta.items() if t in self.rareza}
        largo = math.sqrt(sum(p * p for p in pesos.values())) or 1
        return {t: p / largo for t, p in pesos.items()}

    def parecido(self, pesos: dict[str, float]) -> np.ndarray:
        """Similitud, de 0 a 1, con cada fragmento."""
        puntajes = np.zeros(self.total)
        for t, peso in pesos.items():
            indices, valores = self.invertido[t]
            puntajes[indices] += peso * valores
        return puntajes

    def buscar(self, pregunta: str, cantidad: int = 6) -> list[int]:
        """Posiciones de los fragmentos más parecidos. Vacío si no comparten nada con la pregunta."""
        puntajes = self.parecido(self._pesar(trozos(pregunta)))
        return [int(i) for i in np.argsort(-puntajes, kind="stable")[:cantidad] if puntajes[i] > MINIMO]

    def centrales(self, cantidad: int) -> list[int]:
        """Fragmentos más representativos del conjunto y distintos entre sí, en orden de lectura."""
        promedio: Counter = Counter()
        for pesos in self.pesos:
            promedio.update(pesos)
        importancia = self.parecido(promedio) / max(1, self.total)
        elegidos: list[int] = []
        repetido = np.zeros(self.total)
        while len(elegidos) < min(cantidad, self.total):
            puntaje = importancia - 0.5 * repetido
            puntaje[elegidos] = -np.inf
            nuevo = int(np.argmax(puntaje))
            elegidos.append(nuevo)
            repetido = np.maximum(repetido, self.parecido(self.pesos[nuevo]))
        return sorted(elegidos)
