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