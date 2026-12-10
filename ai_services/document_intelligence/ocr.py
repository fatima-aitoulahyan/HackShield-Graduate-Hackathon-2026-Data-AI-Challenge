"""OCR avec Tesseract (pytesseract).

Installation :
  - Ubuntu/Debian : sudo apt install tesseract-ocr tesseract-ocr-fra
  - Windows       : installer Tesseract (UB Mannheim) + ajouter au PATH
                    (ou définir TESSERACT_CMD=C:\\Program Files\\Tesseract-OCR\\tesseract.exe)

Variables d'environnement : OCR_LANG (défaut "fra+eng"), TESSERACT_CMD.
Pour PaddleOCR, il suffit de remplacer le corps de `ocr_image` : le reste du service
n'attend qu'un texte en sortie.
"""
import os

from PIL import Image, ImageOps


class OcrUnavailable(RuntimeError):
    pass


def _pytesseract():
    try:
        import pytesseract
    except ImportError as exc:
        raise OcrUnavailable("pytesseract n'est pas installé (pip install pytesseract).") from exc
    cmd = os.getenv("TESSERACT_CMD")
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd
    return pytesseract


def is_available():
    try:
        _pytesseract().get_tesseract_version()
        return True
    except Exception:
        return False


def _pick_lang(pytesseract):
    wanted = os.getenv("OCR_LANG", "fra+eng").split("+")
    try:
        installed = set(pytesseract.get_languages(config=""))
    except Exception:
        return "eng"
    usable = [lang for lang in wanted if lang in installed]
    return "+".join(usable) if usable else "eng"


def preprocess(image):
    """Niveaux de gris + contraste + agrandissement des petites images."""
    img = ImageOps.exif_transpose(image).convert("L")
    img = ImageOps.autocontrast(img)
    if max(img.size) < 1500:
        img = img.resize((img.width * 2, img.height * 2), Image.LANCZOS)
    return img


def ocr_image(image, lang=None):
    pytesseract = _pytesseract()
    try:
        return pytesseract.image_to_string(
            preprocess(image), lang=lang or _pick_lang(pytesseract), config="--psm 6"
        ).strip()
    except pytesseract.TesseractNotFoundError as exc:
        raise OcrUnavailable("Tesseract n'est pas installé sur la machine.") from exc
