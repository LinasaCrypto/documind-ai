# Cambios

## 1.1.0 — 2026-12-29

- Cada persona puede cambiar su contraseña; al hacerlo se cierran sus otras sesiones.
- Nuevo comando para recuperar el acceso: `python -m app.cuentas --clave correo`.
- Corregido: un número o una fecha fuera de rango provocaba un error 500; ahora se explica el problema.
- La imagen de Docker informa si la aplicación responde (`HEALTHCHECK`).

## 1.0.0 — 2026-12-26

Primera versión.

- Lectura de PDF con texto, y OCR opcional para escaneos.
- Buscador propio, con evaluación reproducible.
- Respuestas con citas comprobadas; si no hay respuesta, lo dice.
- Resumen con páginas e historial de preguntas.
- Cada persona ve solo sus documentos; al borrar uno se borra todo lo relacionado.
