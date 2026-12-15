"""Validation des fichiers image uploadés (US8).

Ce module vérifie qu'un fichier reçu par l'API est une image PNG/JPEG valide
avant tout traitement. Le fichier est lu et validé en mémoire uniquement.
"""

from io import BytesIO

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

# Contraintes de validation (centralisées pour réutilisation / tests).
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
ALLOWED_MIME_TYPES = {"image/jpeg", "image/png"}
MAX_SIZE = 10 * 1024 * 1024  # 10 Mo
MAX_DIMENSION = 4096


async def validate_file(file: UploadFile) -> bytes:
    """Valide un fichier image uploadé et retourne son contenu en bytes.

    Étapes :
    1. Extension du nom de fichier.
    2. Type MIME déclaré par le client.
    3. Taille maximale (lecture en mémoire, bornée).
    4. Contenu réel via Pillow (format et dimensions).

    Le fichier n'est jamais écrit sur disque et son nom n'est jamais réutilisé
    pour construire un chemin.
    """
    # Étape 1 : extension (gère l'absence de point / nom vide).
    filename = file.filename or ""
    dot_index = filename.rfind(".")
    extension = filename[dot_index:].lower() if dot_index != -1 else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Extension de fichier non autorisée.")

    # Étape 2 : type MIME déclaré.
    if file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(status_code=400, detail="Type MIME non autorisé.")

    # Étape 3 : taille (lecture bornée en mémoire, sans écriture disque).
    content = await file.read(MAX_SIZE + 1)
    if len(content) > MAX_SIZE:
        raise HTTPException(status_code=413, detail="Fichier trop volumineux (max 10 Mo).")

    # Étape 4 : contenu réel de l'image.
    try:
        img = Image.open(BytesIO(content))
        img.verify()
        # Réouverture nécessaire après verify() pour accéder aux attributs.
        img = Image.open(BytesIO(content))
        if img.format not in ("JPEG", "PNG"):
            raise HTTPException(status_code=400, detail="Format réel non autorisé.")
        if img.width > MAX_DIMENSION or img.height > MAX_DIMENSION:
            raise HTTPException(status_code=400, detail="Dimensions d'image trop grandes.")
    except HTTPException:
        # On relaie les erreurs métier sans les transformer.
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
        # Message générique : aucun détail interne n'est exposé.
        raise HTTPException(status_code=400, detail="Contenu d'image invalide.")

    return content
