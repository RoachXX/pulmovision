"""Service d'analyse : charge le modèle une seule fois et expose analyser().

Partagé par /predict (US6) et /report (US17).
"""
import sys
from pathlib import Path

# src/ est à côté de api/ : on l'ajoute au chemin de Python pour pouvoir
# importer inference.py et preprocessing.py.
_SRC = Path(__file__).resolve().parent.parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

_predict = None


class ModeleIndisponible(RuntimeError):
    """Le modèle n'a pas pu être chargé."""


def charger():
    """Charge le modèle (une seule fois) et renvoie la fonction predict."""
    global _predict
    if _predict is None:
        try:
            from inference import predict  # charge le modèle à cet instant
        except Exception as exc:
            raise ModeleIndisponible("Modèle indisponible.") from exc
        _predict = predict
    return _predict


def analyser(data: bytes) -> dict:
    """Analyse une image (octets PNG/JPEG).

    Renvoie {"label": "pneumonia" | "normal", "confidence": float}.
    Lève ValueError si l'image est refusée.
    Lève ModeleIndisponible si le modèle n'a pas pu être chargé.
    """
    return charger()(data)


def expliquer(data: bytes) -> bytes:
    """Carte de chaleur superposée à la radiographie (PNG 224x224).
    Lève ValueError si l'image est refusée, ModeleIndisponible si le modèle manque."""
    charger()  # lève ModeleIndisponible si le modèle ne peut pas être chargé
    from io import BytesIO

    import inference

    carte = inference.gradcam_vit(data)
    image = inference.overlay_heatmap(data, carte)
    tampon = BytesIO()
    image.save(tampon, format="PNG")
    return tampon.getvalue()


def lire_image(data: bytes):
    """Radiographie décodée comme pour le modèle (EXIF, PNG 16 bits, RGB)."""
    from preprocessing import load_image

    return load_image(data)
