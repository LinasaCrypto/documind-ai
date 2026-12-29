"""Del PDF a fragmentos con su número de página. El archivo es un dato no confiable."""

import io
import shutil
import subprocess

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app import config
from app.errores import Fallo

MAX_BYTES = 15 * 1024 * 1024
MAX_PAGINAS = 300
MAX_TEXTO = 1_500_000
MAX_PAGINAS_OCR = 30
TAMANO = 900  # caracteres por fragmento
SOLAPE = 150  # texto repetido entre fragmentos, para no cortar una idea
IDIOMA_OCR = config.texto("IDIOMA_OCR", "spa")


def ocr_disponible() -> bool:
    """El OCR es opcional: necesita el programa Tesseract y la biblioteca pypdfium2."""
    try:
        import pypdfium2  # noqa: F401
    except ImportError:
        return False
    return shutil.which("tesseract") is not None


def leer(datos: bytes) -> dict:
    if len(datos) > MAX_BYTES:
        raise Fallo("El PDF pesa más de 15 MB.", 413)
    if not datos.startswith(b"%PDF-"):
        raise Fallo("El archivo no es un PDF.")
    try:
        lector = PdfReader(io.BytesIO(datos))
        if lector.is_encrypted and not lector.decrypt(""):
            raise Fallo("El PDF está protegido con contraseña.")
        if len(lector.pages) > MAX_PAGINAS:
            raise Fallo(f"El PDF tiene más de {MAX_PAGINAS} páginas.")
        paginas = [" ".join((p.extract_text() or "").split()) for p in lector.pages]
    except (PyPdfError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as error:
        raise Fallo("No se pudo leer el PDF. Puede estar dañado.") from error
    vacias = [i for i, texto in enumerate(paginas) if len(texto) < 20]
    leidas = _ocr(datos, vacias[:MAX_PAGINAS_OCR]) if vacias and ocr_disponible() else {}
    for i, texto in leidas.items():
        paginas[i] = texto
    if not any(paginas):
        ayuda = "" if ocr_disponible() else " Parece escaneado: activa el OCR como indica el README."
        raise Fallo(f"El PDF no tiene texto que se pueda leer.{ayuda}")
    if sum(map(len, paginas)) > MAX_TEXTO:
        raise Fallo("El PDF tiene demasiado texto.")
    con_ocr = sum(bool(t) for t in leidas.values())
    return {"paginas": paginas, "ocr": con_ocr, "vacias": sum(not p for p in paginas)}


def _ocr(datos: bytes, numeros: list[int]) -> dict[int, str]:
    import pypdfium2

    textos = {}
    documento = pypdfium2.PdfDocument(datos)
    try:
        for i in numeros:
            pagina = documento[i]
            # 200 puntos por pulgada, sin pasar de 3000 px por lado.
            escala = min(200 / 72, 3000 / max(pagina.get_size()))
            imagen = io.BytesIO()
            pagina.render(scale=escala, grayscale=True).to_pil().save(imagen, "PNG")
            proceso = subprocess.run(
                ["tesseract", "stdin", "stdout", "-l", IDIOMA_OCR],
                input=imagen.getvalue(),
                capture_output=True,
                timeout=60,
                check=True,
            )
            textos[i] = " ".join(proceso.stdout.decode("utf-8", "replace").split())
    except (pypdfium2.PdfiumError, subprocess.SubprocessError, OSError) as error:
        raise Fallo("Falló el reconocimiento de texto. Revisa que Tesseract tenga el idioma instalado.") from error
    finally:
        documento.close()
    return textos


def dividir(paginas: list[str]) -> list[dict]:
    """Cada fragmento pertenece a una sola página: así la cita siempre es exacta."""
    fragmentos = []
    for numero, texto in enumerate(paginas, 1):
        inicio = 0
        while inicio < len(texto):
            fin = min(inicio + TAMANO, len(texto))
            if fin < len(texto):
                mitad = inicio + TAMANO // 2
                # Mejor al final de una frase; si no hay, en un espacio.
                corte = max(texto.rfind(". ", mitad, fin) + 1, 0) or texto.rfind(" ", mitad, fin)
                fin = corte if corte > 0 else fin
            fragmentos.append({"pagina": numero, "texto": texto[inicio:fin].strip()})
            if fin >= len(texto):
                break
            espacio = texto.find(" ", max(inicio + 1, fin - SOLAPE), fin)
            inicio = espacio + 1 if espacio != -1 else fin
    return fragmentos
