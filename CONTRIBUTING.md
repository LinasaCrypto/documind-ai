# Cómo contribuir

1. Abre un *issue* que describa el problema o la mejora.
2. Crea una rama, haz el cambio y agrega una prueba que falle sin él.
3. Ejecuta `ruff check .` y `pytest`; ambos deben pasar.
4. Los cambios de esquema van en un archivo nuevo dentro de `app/migraciones/`. No edites los que ya existen.
5. Usa solo datos ficticios en pruebas y capturas.
