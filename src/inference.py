"""Inférence PulmoVision : image -> classe + probabilité."""
from io import BytesIO

import torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModelForImageClassification

from preprocessing import preprocess_image

MODEL_ID = "lxyuan/vit-xray-pneumonia-classification"
# Version figée du modèle : les poids téléchargés ne peuvent pas changer sans prévenir.
MODEL_REVISION = "2187224687021e1dac2d850bb18e40b8a6f7bf7b"

# _processor n'est plus utilisé pour le prétraitement (voir preprocessing.py).
# Il reste défini pour ne pas casser les imports existants (notebooks).
_processor = AutoImageProcessor.from_pretrained(MODEL_ID, revision=MODEL_REVISION)
_model = AutoModelForImageClassification.from_pretrained(
    MODEL_ID,
    revision=MODEL_REVISION,
    use_safetensors=True,
)
_model.eval()


def to_source(image):
    """Accepte un chemin, des octets, un fichier ouvert ou une PIL.Image.
    Une PIL.Image est convertie en octets PNG (sans perte) pour être lue par
    preprocess_image. Inutile dès que preprocessing.py gère PIL.Image."""
    if isinstance(image, Image.Image):
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()
    return image


def preprocess(image):
    """Prétraitement du projet (US2) : tenseur (1, 3, 224, 224)."""
    return preprocess_image(to_source(image))


def predict(image):
    """Renvoie {"label": "pneumonia" | "normal", "confidence": float}.
    Lève PreprocessingError (sous-classe de ValueError) si l'image est refusée."""
    pixel_values = preprocess(image)
    with torch.no_grad():
        logits = _model(pixel_values=pixel_values).logits
    probs = torch.softmax(logits, dim=-1)[0]
    idx = int(probs.argmax())
    return {
        "label": _model.config.id2label[idx].lower(),
        "confidence": round(float(probs[idx]), 4),
    }