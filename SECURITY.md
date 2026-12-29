# Seguridad

No publiques una vulnerabilidad en un *issue*. Usa **Security → Report a vulnerability** en GitHub.

## Datos y privacidad

- Con la IA activada, tu pregunta y los fragmentos elegidos se envían a la API de Anthropic; al resumir, el texto del documento.
- Sin clave, nada sale del servidor.
- La interfaz de administración no muestra documentos.

## Antes de un uso real

- Deja `DATOS_DEMO` vacío: las contraseñas de demostración son públicas.
- Sirve la aplicación por HTTPS y activa `COOKIE_SEGURA=1`.
- El límite de intentos vive en memoria: sirve para un solo proceso. Detrás de un proxy, configura `--forwarded-allow-ips` en Uvicorn para que use la IP real.
