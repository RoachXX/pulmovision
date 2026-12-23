"""Compte rendu formel rédigé par Gemini pour le rapport PDF.

Gemini reçoit la radiographie (ré-encodée, sans métadonnées ni nom de fichier), le verdict
du modèle et sa probabilité. Il décrit prudemment ce qu'il voit, sans poser de diagnostic.

Clé API : fournie par l'utilisateur (en-tête X-Gemini-Key) ou, à défaut, variable
d'environnement GEMINI_API_KEY. Jamais dans le dépôt, jamais dans les logs.

Variables d'environnement :
    GEMINI_API_KEY  clé de repli. Absente et aucune clé fournie : pas de compte rendu.
    GEMINI_MODEL    modèle utilisé (défaut : gemini-flash-latest)

ATTENTION : l'image quitte la machine. À utiliser avec des radiographies de test uniquement.
"""
import base64
import logging
import os
from io import BytesIO

import httpx
from PIL import Image

logger = logging.getLogger("pulmovision")

URL = "https://generativelanguage.googleapis.com/v1beta/models/{modele}:generateContent"
MODELE_PAR_DEFAUT = "gemini-flash-latest"
MODELE_DE_REPLI = "gemini-flash-lite-latest"  # essayé si le premier échoue
DELAI_SECONDES = 25.0  # par essai
CODES_A_REESSAYER = {404, 429, 500, 502, 503, 504}
LONGUEUR_MAX = 3000
TAILLE_IMAGE_MAX = 1024

LABELS_FR = {"normal": "normal (absence d'anomalie évocatrice de pneumonie)",
             "pneumonia": "pneumonie (anomalie compatible avec une pneumonie)"}
STATUTS_FR = {"pending": "en attente de relecture",
              "validated": "validé par un relecteur",
              "corrected": "corrigé par un relecteur"}

TEXTE_SECOURS = (
    "Le compte rendu rédigé automatiquement n'a pas pu être généré. "
    "Le résultat du modèle figure dans la conclusion de ce rapport et doit être interprété "
    "par un médecin."
)


def _image_base64(image: Image.Image) -> str:
    """JPEG réduit, sans EXIF ni nom de fichier."""
    img = image.convert("RGB")
    img.thumbnail((TAILLE_IMAGE_MAX, TAILLE_IMAGE_MAX))
    tampon = BytesIO()
    img.save(tampon, "JPEG", quality=85)
    return base64.b64encode(tampon.getvalue()).decode()


def _consigne(label: str, confidence: float, statut: str | None, avec_image: bool) -> str:
    pct = round(min(max(confidence, 0.0), 1.0) * 100)
    lignes = [
        "Tu rédiges, en français, le brouillon d'un compte rendu formel de radiographie",
        "thoracique, destiné à être relu, corrigé puis signé par un médecin.",
        f"Résultat du modèle d'IA de classification : {LABELS_FR.get(label, label)}.",
        f"Probabilité estimée par ce modèle : {pct} %.",
    ]
    if statut in STATUTS_FR:
        lignes.append(f"Statut de relecture : {STATUTS_FR[statut]}.")
    if avec_image:
        lignes += [
            "La radiographie est jointe. Décris de façon prudente et factuelle ce qui est",
            "visible (qualité de l'image, champs pulmonaires, silhouette cardiaque, médiastin,",
            "coupoles, éventuelles zones d'opacité ou de transparence anormale), en indiquant",
            "à chaque fois qu'il s'agit d'une impression à confirmer. Si un élément n'est pas",
            "évaluable sur cette image, dis-le au lieu de le deviner.",
        ]
    else:
        lignes.append("Reformule uniquement ces éléments, sans ajouter d'observation.")
    lignes += [
        "Règles strictes : n'invente rien, ne pose aucun diagnostic définitif, ne propose",
        "aucun traitement, ne donne aucune information sur le patient (nom, âge, sexe).",
        "Utilise le conditionnel et des formules comme « semble », « évoque », « à confirmer ».",
        "N'ajoute aucun avertissement ni mention sur l'IA : ils figurent déjà dans le rapport.",
        "Entre 6 et 10 phrases, en paragraphes, sans titre, sans liste, sans mise en forme.",
    ]
    return "\n".join(lignes)


def generer_compte_rendu(label: str, confidence: float, statut: str | None = None,
                         image: Image.Image | None = None,
                         cle: str | None = None) -> str | None:
    """Renvoie le texte du compte rendu.

    - None si aucune clé n'est disponible (ni fournie, ni GEMINI_API_KEY) : le rapport
      garde alors son contenu sans compte rendu.
    - TEXTE_SECOURS si l'appel échoue : le rapport sort quand même.
    Cette fonction ne lève jamais d'exception.
    """
    cle = (cle or os.getenv("GEMINI_API_KEY") or "").strip()
    if not cle:
        return None
    modele = os.getenv("GEMINI_MODEL", MODELE_PAR_DEFAUT)
    modeles = list(dict.fromkeys([modele, MODELE_DE_REPLI]))  # sans doublon
    try:
        parties = [{"text": _consigne(label, confidence, statut, image is not None)}]
        if image is not None:
            parties.append({"inline_data": {"mime_type": "image/jpeg",
                                            "data": _image_base64(image)}})
    except Exception as erreur:
        logger.warning("Compte rendu Gemini indisponible (%s)", type(erreur).__name__)
        return TEXTE_SECOURS

    for nom in modeles:
        try:
            reponse = httpx.post(
                URL.format(modele=nom),
                headers={"x-goog-api-key": cle},
                json={"contents": [{"parts": parties}]},
                timeout=DELAI_SECONDES,
            )
            reponse.raise_for_status()
            morceaux = reponse.json()["candidates"][0]["content"]["parts"]
            texte = "".join(p.get("text", "") for p in morceaux).strip()
            if not texte:
                raise ValueError("Réponse vide")
            return texte[:LONGUEUR_MAX]
        except Exception as erreur:
            # Type et code HTTP seulement : le message complet pourrait contenir la clé.
            code = getattr(getattr(erreur, "response", None), "status_code", None)
            logger.warning("Compte rendu Gemini indisponible (%s, code HTTP %s, modèle %s)",
                           type(erreur).__name__, code, nom)
            if code is not None and code not in CODES_A_REESSAYER:
                break  # clé ou requête refusée : un autre modèle n'y changera rien
    return TEXTE_SECOURS