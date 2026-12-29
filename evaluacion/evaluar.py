"""Mide si el buscador encuentra la página correcta. Uso: python -m evaluacion.evaluar

recall@k: en cuántas preguntas la página correcta está entre las k primeras.
MRR: promedio de 1/puesto; 1.0 significa que siempre sale primera.
"""

import json
import math
from collections import Counter
from pathlib import Path

from app.buscador import Indice
from app.lectura import dividir
from app.texto import palabras

DATOS = json.loads((Path(__file__).parent / "reglamento.json").read_text(encoding="utf-8"))


def bm25(textos: list[str], pregunta: str) -> list[int]:
    """Punto de comparación: el algoritmo clásico, que solo encuentra palabras iguales."""
    documentos = [Counter(palabras(t)) for t in textos]
    promedio = sum(sum(d.values()) for d in documentos) / len(documentos)
    puntajes = [0.0] * len(textos)
    for p in set(palabras(pregunta)):
        con_ella = sum(p in d for d in documentos)
        rareza = math.log(1 + (len(textos) - con_ella + 0.5) / (con_ella + 0.5))
        for i, d in enumerate(documentos):
            puntajes[i] += rareza * d[p] * 2.5 / (d[p] + 1.5 * (0.25 + 0.75 * sum(d.values()) / promedio))
    return [i for i in sorted(range(len(textos)), key=lambda i: -puntajes[i])[:10] if puntajes[i] > 0]


def medir(metodo: str) -> dict:
    fragmentos = dividir(DATOS["paginas"])
    textos = [f["texto"] for f in fragmentos]
    indice = Indice(textos)
    puestos = []
    for pregunta, correcta in DATOS["preguntas"]:
        hallados = bm25(textos, pregunta) if metodo == "bm25" else indice.buscar(pregunta, 10)
        paginas = [fragmentos[i]["pagina"] for i in hallados]
        puestos.append(paginas.index(correcta) + 1 if correcta in paginas else None)
    total = len(puestos)
    return {
        **{f"recall@{k}": sum(p is not None and p <= k for p in puestos) / total for k in (1, 3, 6)},
        "mrr": sum(1 / p for p in puestos if p) / total,
        "fallidas": [q for (q, _), p in zip(DATOS["preguntas"], puestos, strict=True) if p is None or p > 6],
    }


if __name__ == "__main__":
    print(f"{len(DATOS['preguntas'])} preguntas sobre {len(DATOS['paginas'])} páginas\n")
    print(f"{'método':10} recall@1  recall@3  recall@6   MRR")
    for metodo in ("bm25", "trozos"):
        r = medir(metodo)
        print(f"{metodo:10} {r['recall@1']:8.2f}  {r['recall@3']:8.2f}  {r['recall@6']:8.2f}  {r['mrr']:4.2f}")
    print("\nNo encontradas entre las 6 primeras:")
    for q in r["fallidas"]:
        print(f"- {q}")
