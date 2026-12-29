# 002. Interfaz en JavaScript sin framework

**Estado:** aceptada

## Contexto

La interfaz son pocas vistas de formularios y listas.

## Decisión

Módulos ES nativos y una función `h()` que crea elementos e inserta el texto siempre como texto.

## Alternativas

React con Vite, que añade compilación y cientos de dependencias.

## Consecuencias

No hay paso de compilación y se evita la inyección de HTML. Si la interfaz creciera mucho, convendría un framework.
