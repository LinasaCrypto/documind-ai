# Pruebas

## Último resultado

Ejecutadas el 26 de diciembre de 2026 con Python 3.13 en Linux:

```
ruff check .           →  All checks passed!
ruff format --check .  →  sin cambios
pytest                 →  44 passed
```

## Windows y Mac

- **Windows:** `Abrir en Windows.bat` se ejecutó con Python 3.11 para Windows en el emulador Wine: instaló, creó una cuenta propia y permitió entrar. También pasó la suite completa. No se probó en un equipo con Windows real, ni la instalación de Python con winget.
- **Mac:** `Abrir en Mac.command` se ejecutó completo, pero en Linux. No se probó en una Mac. Se comprobó que todas las bibliotecas tienen versión para Mac con chip Apple e Intel.
- GitHub Actions repite las pruebas en Linux, Windows y Mac reales cuando se sube el repositorio.

## Qué cubren

- PDF falsos, dañados, protegidos, largos y escaneados.
- OCR real sobre una imagen generada.
- Citas verdaderas, alteradas e inventadas.
- Un documento que intenta dar órdenes.
- Calidad mínima del buscador frente a BM25.
- La API de Claude contra un servidor simulado.
- Cuentas, sesiones, permisos, límite de intentos y arranque con datos de demostración.

Además se recorrieron todas las pantallas en Chrome, a 1280 y 390 px de ancho, sin errores de consola ni desplazamiento horizontal, y se completó el recorrido principal con clics reales.

## Qué no se probó

- La calidad de las respuestas y de la ampliación con el modelo real: requiere una clave de API.
- PDF con tablas complejas o varias columnas.
- En GitHub Actions, la prueba de OCR se omite porque ese equipo no trae Tesseract.
- La construcción de la imagen de Docker: el entorno de desarrollo no la permitía.

## Lista de seguridad

- [x] Sin claves ni datos reales en el repositorio.
- [x] Permisos comprobados en el servidor, no solo en la interfaz.
- [x] Entradas validadas y consultas SQL con parámetros.
- [x] Registros sin contraseñas ni contenido privado.
- [ ] Auditoría externa.
