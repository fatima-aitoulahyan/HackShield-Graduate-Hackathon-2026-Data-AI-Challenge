import os
from django.core.exceptions import ValidationError

MAX_DOCUMENT_SIZE = 10 * 1024 * 1024  # 10 Mo
MAX_IMAGE_SIZE = 8 * 1024 * 1024      # 8 Mo
DOCUMENT_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def _check(file, allowed, max_size, label):
    ext = os.path.splitext(file.name)[1].lower()
    if ext not in allowed:
        raise ValidationError(
            f"Extension '{ext}' non autorisée pour {label}. Autorisées : {', '.join(sorted(allowed))}"
        )
    if file.size > max_size:
        raise ValidationError(
            f"Fichier trop volumineux ({file.size / 1024 / 1024:.1f} Mo). Maximum : {max_size // 1024 // 1024} Mo."
        )


def validate_document_file(file):
    _check(file, DOCUMENT_EXTENSIONS, MAX_DOCUMENT_SIZE, "un document")


def validate_image_file(file):
    _check(file, IMAGE_EXTENSIONS, MAX_IMAGE_SIZE, "une image")
