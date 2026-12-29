# 003. Buscar por trozos de palabra

**Estado:** aceptada

## Contexto

Se necesitaba un buscador que funcione sin descargar modelos ni enviar los documentos a otro servicio. La API de Claude no ofrece vectores semánticos.

## Decisión

TF-IDF con trozos de cuatro letras. Se eligió midiendo: BM25 obtuvo 0.61 de MRR; LSA sobre palabras, lo mismo; trozos, 0.76.

## Alternativas

Un modelo local de vectores, que pesa cientos de megabytes, o un servicio externo.

## Consecuencias

Es liviano y se puede explicar. No entiende sinónimos por sí solo; `Indice` es la pieza a reemplazar si se agrega un modelo.
