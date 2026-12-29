# Arquitectura

Un monolito modular con un RAG completo: leer, dividir, buscar, responder y comprobar. El PDF se lee antes de abrir la base y la IA se consulta con la base cerrada, para no bloquear a otras personas. Evaluación del buscador: 35 preguntas, recall@6 de 0.89 y MRR de 0.76, frente a 0.69 y 0.61 de BM25.

```mermaid
flowchart LR
  P[PDF] --> L[lectura.py] -->|fragmentos con página| D[(SQLite)]
  L -.->|si está escaneado| O[Tesseract]
  Q[Pregunta] -->|sinónimos, con IA| B[buscador.py]
  D --> B -->|6 fragmentos| R[respuestas.py]
  R -->|con clave| C[API de Claude] --> V{¿La cita existe?}
  V -->|sí| S[Afirmación con página]
  V -->|no| N[Marcada como no comprobable]
```

## Módulos

| Archivo | Responsabilidad |
|---|---|
| `app/lectura.py` | PDF, OCR y división en fragmentos de una sola página. |
| `app/buscador.py` | Índice por trozos de palabra y frases centrales. |
| `app/respuestas.py` | Prompts CRISPE, respuesta y comprobación de citas. |
| `app/ia.py` | Llamadas a la API de Claude y sus errores. |
| `app/main.py` | Rutas, permisos, límites e índices en memoria. |
| `evaluacion/` | Preguntas de prueba y medición. |
| `app/iniciar.py` | Menú de inicio con doble clic. |
| `app/servidor.py` | Arranque, cabeceras de seguridad y mensajes de error. |
| `app/seguridad.py` | Contraseñas, sesiones, roles y límites. |
| `app/cuentas.py` | Acceso, registro y administración de cuentas. |
| `app/bd.py` | Conexiones, transacciones y migraciones. |
| `app/static/base.js` | Componentes de interfaz y navegación, sin librerías. |

## Modelo de datos

```mermaid
erDiagram
usuarios ||--o{ documentos : sube
  documentos ||--|{ fragmentos : se_divide
  usuarios ||--o{ consultas : pregunta
  documentos |o--o{ consultas : responde
```

El esquema completo, con claves, restricciones e índices, está en `app/migraciones/`. Las fechas se guardan en UTC. El índice de búsqueda no se guarda: se calcula en memoria a partir de los fragmentos.

## Errores

Las reglas de negocio lanzan `Fallo` con un mensaje para el usuario y su código HTTP. Cualquier otro error se registra en el servidor y la página solo muestra un mensaje genérico. Si algo falla a mitad de una petición, la transacción se deshace completa.

## Despliegue

Es un solo proceso con una base SQLite: basta un servidor pequeño con Docker, HTTPS delante, `COOKIE_SEGURA=1` y `DATOS_DEMO` vacío. Copia de seguridad: `sqlite3 datos/app.db ".backup copia.db"`. No está desplegado en ningún sitio público.
