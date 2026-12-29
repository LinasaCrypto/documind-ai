import numpy as np

from app.buscador import Indice, trozos
from app.lectura import TAMANO, dividir
from evaluacion.evaluar import medir


def test_encuentra_palabras_de_la_misma_familia():
    indice = Indice(["La inscripción es gratuita.", "El horario de verano.", "Prohibido fumar."])
    assert indice.buscar("¿Dónde me inscribo?") == [0]
    assert indice.buscar("HORARIOS") == [1]


def test_sin_parecido_no_inventa_resultados():
    indice = Indice(["La inscripción es gratuita.", "El horario de verano."])
    assert indice.buscar("xyz") == [] and indice.buscar("¿¡!?") == [] and indice.buscar("de la el") == []


def test_parecido_entre_cero_y_uno():
    indice = Indice(["uno dos tres", "dos tres cuatro", "cinco"])
    p = indice.parecido(indice.pesos[0])
    assert np.isclose(p[0], 1) and 0 < p[1] < 1 and p[2] == 0


def test_trozos_ignoran_tildes_y_palabras_vacias():
    assert trozos("La ACCIÓN") == trozos("accion")


def test_calidad_minima_de_la_busqueda():
    """Avisa si un cambio empeora el buscador. Las cifras actuales están en docs/ARCHITECTURE.md."""
    actual, clasico = medir("trozos"), medir("bm25")
    assert actual["recall@6"] >= 0.85 and actual["mrr"] >= 0.70
    assert actual["mrr"] > clasico["mrr"]


def test_fragmentos_de_una_sola_pagina_y_con_solape():
    texto = " ".join(f"Frase número {i} del texto." for i in range(120))
    fragmentos = dividir([texto, "", "Página tres."])
    assert {f["pagina"] for f in fragmentos} == {1, 3} and fragmentos[-1]["texto"] == "Página tres."
    primera = [f["texto"] for f in fragmentos if f["pagina"] == 1]
    assert all(len(t) <= TAMANO for t in primera)
    # Nada se pierde al dividir.
    assert all(any(f"Frase número {i} del texto." in t for t in primera) for i in range(120))


def test_texto_sin_espacios_no_se_repite_sin_fin():
    assert len(dividir(["a" * 5000])) == 6


def test_frases_centrales_distintas():
    textos = ["El riego por goteo ahorra agua."] * 3 + ["El abono se aplica cada mes.", "El riego se hace de noche."]
    elegidos = Indice(textos).centrales(3)
    assert len({textos[i] for i in elegidos}) == 3
