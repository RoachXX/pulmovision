"""Décodage de la radiographie pour l'affichage (interface Streamlit).

Même logique que `load_image` de src/preprocessing.py (EXIF, PNG 16 bits, RGB), mais sans
torch : l'original affiché à côté de la carte de chaleur est ainsi le même que celui
que voit le modèle. Le test api/test_vue_image.py vérifie que les deux restent identiques.
"""
from io import BytesIO

import numpy as np
from PIL import Image, ImageOps


def vers_rgb(data: bytes) -> Image.Image:
    image = Image.open(BytesIO(data))
    image.load()
    image = ImageOps.exif_transpose(image)
    # PNG 16 bits : sans mise à l'échelle, convert("RGB") sature en blanc.
    if image.mode.startswith("I"):
        pixels = np.asarray(image, dtype=np.float32) / 257.0
        image = Image.fromarray(pixels.clip(0, 255).round().astype(np.uint8))
    return image.convert("RGB")