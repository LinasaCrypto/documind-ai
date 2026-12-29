# DocuMind

[![Pruebas](https://github.com/LinasaCrypto/documind-ai/actions/workflows/pruebas.yml/badge.svg)](https://github.com/LinasaCrypto/documind-ai/actions/workflows/pruebas.yml)

Sube un PDF y pregúntale. Cada afirmación llega con la frase y la página de donde sale, y el servidor comprueba que esa frase exista de verdad en el documento.

![Búsqueda sin IA: pasajes con su página](docs/captura.png)

![Frases destacadas de un documento](docs/captura-documento.png)

*Capturas reales de la aplicación con datos ficticios.*

## Qué hace

- Lectura de PDF con texto, y OCR opcional para escaneos.
- Buscador propio, con evaluación reproducible.
- Respuestas con citas comprobadas; si no hay respuesta, lo dice.
- Resumen con páginas e historial de preguntas.
- Cada persona ve solo sus documentos; al borrar uno se borra todo lo relacionado.

## Qué es real y qué es simulado

| Función | Estado |
|---|---|
| Lectura, búsqueda, historial y borrado | Reales |
| OCR | Real y probado con Tesseract 5. Requiere instalarlo aparte |
| Respuestas y resúmenes con IA | Implementados con la API de Claude y probados contra un servidor simulado; **no** probados con una clave real |
| Sin clave | Muestra pasajes del documento; no finge respuestas |
| Documento de ejemplo | Reglamento ficticio |

**Tecnologías:** Python, FastAPI, SQLite, NumPy, pypdf, Tesseract, API de Claude, JavaScript, pytest, Docker, GitHub Actions.

## Instalación

| Sistema | Qué abrir con doble clic |
|---|---|
| Windows 10 u 11 | `Abrir en Windows.bat` |
| Mac | `Abrir en Mac.command` |

Si descargaste un ZIP, extráelo primero. La primera vez se instala lo necesario, así que hace falta internet. Si falta Python, el mismo archivo te ayuda a instalarlo. Después elige:

1. **Probar con datos de ejemplo.** Muestra las cuentas ficticias con las que puedes entrar.
2. **Usar con mis datos.** Crea tu cuenta y empieza vacío. Todo queda en `datos/mis-datos.db`: copia ese archivo, con la aplicación cerrada, para tener un respaldo.
3. **Abrir la configuración.** Ahí se pegan las claves y conexiones.

Solo se puede entrar desde tu propio equipo. Para que otras personas lo usen hay que publicarlo en un servidor.

### Si el sistema muestra un aviso

Aparece porque el archivo viene de internet y no lleva una firma de pago. Ábrelo solo si lo descargaste de este repositorio.

- **Windows:** pulsa **Más información → Ejecutar de todas formas**, o **Ejecutar**. Si el Control inteligente de aplicaciones lo bloquea, borra la carpeta extraída, haz clic derecho en el ZIP, **Propiedades → Desbloquear**, y extráelo otra vez.
- **Mac:** cierra el aviso y ve a **Configuración del Sistema → Privacidad y seguridad → Abrir igualmente**. Si dice que no tienes permisos, abre Terminal, escribe `sh ` con un espacio, arrastra el archivo a la ventana y pulsa Enter.

### Con comandos

Necesitas [Python 3.11 o superior](https://www.python.org/downloads/). Abre una terminal dentro de la carpeta del proyecto.

**Windows**

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python -m uvicorn app.main:app --reload
```

**Mac o Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
.venv/bin/python -m uvicorn app.main:app --reload
```

Abre <http://localhost:8000>. Con `DATOS_DEMO=1` se crean estas cuentas ficticias:

| Rol | Correo | Contraseña |
|---|---|---|
| Lectura | `lector@demo.pe` | `demo-1234` |
| Administración | `admin@demo.pe` | `demo-1234` |

Para un uso real, deja `DATOS_DEMO` vacío, borra la carpeta `datos/` y crea tu cuenta con `python -m app.cuentas "Tu nombre" tu@correo.com`, usando el Python de `.venv`.

La contraseña se cambia pulsando tu nombre, arriba a la derecha. Si la olvidaste, cierra la aplicación y ejecuta `python -m app.cuentas --clave tu@correo.com`. Si usas el menú de inicio, agrega antes `RUTA_BD=datos/mis-datos.db` a tu archivo `.env`.

### Activar la IA

Sin clave, muestra los pasajes más parecidos y frases destacadas del propio texto, y lo indica en pantalla. Con clave, Claude hace tres cosas: amplía la búsqueda con sinónimos, redacta la respuesta con citas y resume. El prompt principal usa el marco **CRISPE** y está en `app/respuestas.py`.

Crea una clave en [platform.claude.com](https://platform.claude.com), escríbela en `.env` como `ANTHROPIC_API_KEY=...` y reinicia. La API se paga por uso.

## Activar el OCR

1. Instala [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html) con el idioma español.
2. Ejecuta `python -m pip install -r requirements-ocr.txt` con el Python de `.venv` y reinicia.
3. La pantalla **Documentos** dirá que las páginas escaneadas se leen con OCR.

## Qué tan bien busca

`python -m evaluacion.evaluar` hace 35 preguntas sobre un reglamento ficticio de 22 páginas y revisa si la página correcta aparece entre las seis que recibe la IA:

| Método | Entre las 6 primeras | Sale primera |
|---|---|---|
| BM25, el clásico de palabras iguales | 69 % | 57 % |
| Trozos de palabra, el que usa DocuMind | 89 % | 69 % |

Es una prueba pequeña, escrita por quien hizo el buscador y usada también para elegirlo: sirve para comparar métodos, no para prometer un resultado. Lo que falla son sinónimos, como «verano» por «enero y febrero». La ampliación con IA apunta a eso, pero su efecto no está medido: hace falta una clave.

## Con Docker

```bash
docker build -t documind-ai .
docker run --rm -p 8000:8000 --env-file .env -v documind-ai:/srv/datos documind-ai
```

## Cómo está hecho

Un monolito modular con un RAG completo: leer, dividir, buscar, responder y comprobar. El PDF se lee antes de abrir la base y la IA se consulta con la base cerrada, para no bloquear a otras personas. Evaluación del buscador: 35 preguntas, recall@6 de 0.89 y MRR de 0.76, frente a 0.69 y 0.61 de BM25.

| Archivo | Responsabilidad |
|---|---|
| `app/lectura.py` | PDF, OCR y división en fragmentos de una sola página. |
| `app/buscador.py` | Índice por trozos de palabra y frases centrales. |
| `app/respuestas.py` | Prompts CRISPE, respuesta y comprobación de citas. |
| `app/ia.py` | Llamadas a la API de Claude y sus errores. |
| `app/main.py` | Rutas, permisos, límites e índices en memoria. |
| `evaluacion/` | Preguntas de prueba y medición. |

Más detalle en [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) y en las [decisiones técnicas](docs/ADR). La documentación interactiva de todas las rutas está en <http://localhost:8000/docs> con la aplicación encendida.

## Pruebas

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m ruff check .
.venv/bin/python -m pytest
```

En Windows cambia `.venv/bin/python` por `.venv\Scripts\python`. Resultados y límites de las pruebas en [docs/TESTING.md](docs/TESTING.md).

## Limitaciones

- Las tablas y columnas pueden leerse en desorden.
- El OCR lee hasta 30 páginas por documento.
- Hasta 20 documentos y 4000 fragmentos por cuenta.
- Los índices viven en la memoria de un solo proceso.

## Licencia

[MIT](LICENSE)
