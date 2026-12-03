"""Inférence PulmoVision : image -> classe + probabilité."""
import torch
from PIL import Image, UnidentifiedImageError
from transformers import AutoImageProcessor, AutoModelForImageClassification

MODEL_ID = "lxyuan/vit-xray-pneumonia-classification"

_processor = AutoImageProcessor.from_pretrained(MODEL_ID)
_model = AutoModelForImageClassification.from_pretrained(MODEL_ID)
_model.eval()


def preprocess(image):
    """Prétraitement provisoire (processeur Hugging Face).
    À remplacer par le module d'Imane (US2) quand il sera prêt.
    Accepte un chemin de fichier ou un objet PIL.Image."""
    if isinstance(image, str):
        try:
            image = Image.open(image)
        except (FileNotFoundError, UnidentifiedImageError) as e:
            raise ValueError(f"Image illisible ou introuvable : {e}")
    image = image.convert("RGB")  # 3 canaux
    return _processor(images=image, return_tensors="pt")


def predict(image):
    """Renvoie {"label": "pneumonia" | "normal", "confidence": float}."""
    inputs = preprocess(image)
    with torch.no_grad():
        logits = _model(**inputs).logits
    probs = torch.softmax(logits, dim=-1)[0]
    idx = int(probs.argmax())
    return {
        "label": _model.config.id2label[idx].lower(),
        "confidence": round(float(probs[idx]), 4),
    }
