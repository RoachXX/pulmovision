"""Prétraitement des radiographies pour PulmoVision (US2).

Reproduit la configuration du processeur de
lxyuan/vit-xray-pneumonia-classification :
RGB, 224 x 224 (bilinéaire), division par 255, moyenne 0.5, écart-type 0.5.
"""
from io import BytesIO
from pathlib import Path
from typing import BinaryIO, Union

import numpy as np
import torch
from PIL import Image, ImageOps

IMAGE_SIZE = (224, 224)
MEAN = 0.5
STD = 0.5
ALLOWED_FORMATS = {"PNG", "JPEG"}  # JPEG couvre .jpg et .jpeg
MAX_BYTES = 10 * 1024 * 1024       # 10 Mo, comme dans l'interface (US4)
MAX_PIXELS = 25_000_000            # protection contre les images "bombes"

ImageSource = Union[str, Path, bytes, BinaryIO, Image.Image]


class PreprocessingError(ValueError):
    """Image refusée. Le message peut être affiché à l'utilisateur."""


def _read_bytes(source: ImageSource) -> bytes:
    try:
        if isinstance(source, bytes):
            data = source
        elif isinstance(source, (str, Path)):
            with open(source, "rb") as f:
                data = f.read(MAX_BYTES + 1)
        else:
            data = source.read(MAX_BYTES + 1)
    except OSError as exc:
        raise PreprocessingError("Impossible de lire le fichier.") from exc

    if not data:
        raise PreprocessingError("Le fichier est vide.")
    if len(data) > MAX_BYTES:
        raise PreprocessingError("Le fichier dépasse la taille maximale de 10 Mo.")
    return data


def _check_pixels(image: Image.Image) -> None:
    if image.width * image.height > MAX_PIXELS:
        raise PreprocessingError("Les dimensions de l'image sont trop grandes.")


def _to_rgb(image: Image.Image) -> Image.Image:
    image = ImageOps.exif_transpose(image)

    # PNG 16 bits : sans mise à l'échelle, convert("RGB") sature en blanc.
    if image.mode.startswith("I"):
        pixels = np.asarray(image, dtype=np.float32) / 257.0
        image = Image.fromarray(pixels.clip(0, 255).round().astype(np.uint8))

    return image.convert("RGB")


def load_image(source: ImageSource) -> Image.Image:
    """Ouvre et valide une image (chemin, bytes, flux ou PIL.Image), renvoie du RGB.

    Une PIL.Image reçue n'est jamais modifiée : on travaille sur une copie.
    """
    try:
        if isinstance(source, Image.Image):
            _check_pixels(source)  # avant la copie, pour ne pas dupliquer une énorme image
            return _to_rgb(source.copy())

        data = _read_bytes(source)
        image = Image.open(BytesIO(data))
        # Le format est détecté sur le contenu, pas sur l'extension.
        if image.format not in ALLOWED_FORMATS:
            raise PreprocessingError("Format non pris en charge (PNG, JPG, JPEG).")
        _check_pixels(image)
        image.load()  # décode tous les pixels : détecte les fichiers tronqués
        return _to_rgb(image)
    except PreprocessingError:
        raise
    except Exception as exc:  # Pillow lève des exceptions variées
        raise PreprocessingError("Fichier corrompu ou qui n'est pas une image.") from exc


def preprocess_image(source: ImageSource) -> torch.Tensor:
    """Transforme une image en entrée du modèle : tenseur (1, 3, 224, 224)."""
    image = load_image(source).resize(IMAGE_SIZE, Image.Resampling.BILINEAR)
    pixels = np.asarray(image, dtype=np.float32) / 255.0
    pixels = (pixels - MEAN) / STD
    return torch.from_numpy(pixels.transpose(2, 0, 1).copy()).unsqueeze(0)
