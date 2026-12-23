"""Inférence PulmoVision : image -> classe + probabilité, et carte de chaleur (US9)."""
import threading
from io import BytesIO

import numpy as np
import torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModelForImageClassification

from preprocessing import load_image, preprocess_image

MODEL_ID = "lxyuan/vit-xray-pneumonia-classification"
# Version figée du modèle : les poids téléchargés ne peuvent pas changer sans prévenir.
MODEL_REVISION = "2187224687021e1dac2d850bb18e40b8a6f7bf7b"

# _processor n'est plus utilisé pour le prétraitement (voir preprocessing.py).
# Il reste défini pour ne pas casser les imports existants (notebooks).
_processor = AutoImageProcessor.from_pretrained(MODEL_ID, revision=MODEL_REVISION)
# attn_implementation="eager" : nécessaire pour récupérer les attentions (carte de chaleur, US9).
_model = AutoModelForImageClassification.from_pretrained(
    MODEL_ID,
    revision=MODEL_REVISION,
    use_safetensors=True,
    attn_implementation="eager",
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


def attention_rollout(image):
    """Carte d'attention (n x n, valeurs entre 0 et 1) : zone la plus influente
    pour le modèle. Ce n'est pas une localisation certaine de lésion.
    Lève PreprocessingError (ValueError) si l'image est refusée."""
    pixel_values = preprocess(image)
    with torch.no_grad():
        out = _model(pixel_values=pixel_values, output_attentions=True)
    if not out.attentions:
        raise RuntimeError(
            "Attentions indisponibles : charger le modèle avec attn_implementation='eager'."
        )
    result = None
    for attn in out.attentions:                      # une matrice par couche
        a = attn[0].mean(dim=0)                      # moyenne des têtes
        a = a + torch.eye(a.size(-1))                # connexion résiduelle
        a = a / a.sum(dim=-1, keepdim=True)          # normalisation
        result = a if result is None else a @ result
    n = int(round((result.size(-1) - 1) ** 0.5))     # 14 pour un ViT 224/16
    mask = result[0, 1:].reshape(n, n)               # jeton CLS -> carrés de l'image
    mask = (mask - mask.min()) / (mask.max() - mask.min() + 1e-8)
    return mask.numpy()


def overlay_heatmap(image, mask, alpha=0.45):
    """Superpose la carte (palette bleu -> rouge) à la radiographie.
    Renvoie une PIL.Image 224x224."""
    # Même chargement que pour l'analyse (rotation EXIF, PNG 16 bits, RGB) et même
    # redimensionnement que le prétraitement : la carte se superpose à ce que voit le modèle.
    base = load_image(bytes(image) if isinstance(image, bytearray) else image)
    base = np.asarray(base.resize((224, 224), Image.Resampling.BILINEAR), dtype=np.float32)
    m = Image.fromarray((mask * 255).astype("uint8")).resize((224, 224), Image.BICUBIC)
    m = np.asarray(m, dtype=np.float32) / 255.0
    couleur = np.stack(
        [
            np.clip(1.5 - np.abs(4 * m - 3), 0, 1),  # rouge
            np.clip(1.5 - np.abs(4 * m - 2), 0, 1),  # vert
            np.clip(1.5 - np.abs(4 * m - 1), 0, 1),  # bleu
        ],
        axis=-1,
    ) * 255
    mixte = (1 - alpha) * base + alpha * couleur
    return Image.fromarray(mixte.astype("uint8"))


def gradcam_vit(image, classe=None, index_couche=-8):
    """Grad-CAM adapté au ViT : carte n x n (valeurs 0..1) de la classe prédite (ou 'classe').
    index_couche : -8 retenu après comparaison sur 40 radios (part de la carte sur la
    bordure : 0,46 contre 0,63 pour l'attention rollout). -1 = dernier bloc.
    Zone la plus influente pour le modèle, pas une localisation certaine de lésion.
    Sûr avec des requêtes simultanées : le hook ne réagit qu'au thread appelant."""
    pixel_values = preprocess(image).clone().requires_grad_(True)
    store = {}
    owner = threading.get_ident()
    # Couche "layernorm_before" choisie, quelle que soit la structure interne de transformers.
    couche = [m for n, m in _model.named_modules() if n.endswith("layernorm_before")][index_couche]

    def hook(module, entree, sortie):
        # Ignore les passages d'autres threads (ex. /predict en parallèle) ou sans gradient.
        if threading.get_ident() == owner and sortie.requires_grad:
            store["act"] = sortie

    h = couche.register_forward_hook(hook)
    try:
        with torch.enable_grad():
            logits = _model(pixel_values=pixel_values).logits
            idx = int(logits.argmax()) if classe is None else int(classe)
            act = store["act"]
            # Gradient du score de la classe par rapport à la couche seulement :
            # aucun gradient n'est accumulé dans les poids du modèle.
            grad = torch.autograd.grad(logits[0, idx], act)[0]
    finally:
        h.remove()
    act = act[0, 1:].detach()                       # jetons-images (sans CLS)
    grad = grad[0, 1:]
    poids = grad.mean(dim=0)                        # importance de chaque canal
    cam = torch.relu((act * poids).sum(dim=1))
    n = int(round(cam.numel() ** 0.5))              # 14
    cam = cam.reshape(n, n)
    cam = (cam - cam.min()) / (cam.max() - cam.min() + 1e-8)
    return cam.numpy()