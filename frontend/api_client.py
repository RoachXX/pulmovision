"""Client API Streamlit centralisé (US11).

Ajoute l'en-tête Bearer du jeton stocké dans st.session_state["jeton"]. Sur une 401,
le jeton est effacé, l'utilisateur est renvoyé vers la connexion avec un message clair.
"""

import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")
API_TIMEOUT = float(os.getenv("API_TIMEOUT", "30"))

_SESSION_EXPIREE = "Session expirée : reconnecte-toi."

# Clés de session liées à l'utilisateur (auth + résultats). Source unique pour logout/expiration.
CLES_SESSION_UTILISATEUR = (
    "jeton",
    "utilisateur_email",
    "prenom",
    "nom",
    "gemini_cle",
    "analyse",
    "rapport",
    "carte",
    "fichier",
    "retour",
)


def effacer_session_utilisateur() -> None:
    """Supprime les données utilisateur de la session (déconnexion ou expiration)."""
    for cle in CLES_SESSION_UTILISATEUR:
        st.session_state.pop(cle, None)


def _jeton() -> str:
    return st.session_state.get("jeton", "")


def _en_tetes() -> dict:
    jeton = _jeton()
    return {"Authorization": f"Bearer {jeton}"} if jeton else {}


def _traiter_401(reponse) -> str:
    effacer_session_utilisateur()
    st.session_state["page"] = "auth"
    st.session_state["message"] = _SESSION_EXPIREE
    st.session_state["auth_mode"] = "connexion"
    st.rerun()
    return _SESSION_EXPIREE


def get(chemin: str, timeout: float | None = None):
    """GET authentifié. Renvoie la réponse ou un message d'erreur (str)."""
    try:
        reponse = requests.get(
            f"{API_URL}{chemin}",
            headers=_en_tetes(),
            timeout=timeout or API_TIMEOUT,
        )
    except requests.exceptions.ConnectionError:
        return "Serveur arrêté ou injoignable : vérifie que l'API est lancée."
    except requests.exceptions.Timeout:
        return "Délai dépassé : le serveur met trop de temps à répondre. Réessaie."
    except requests.exceptions.RequestException:
        return "Erreur de communication avec le serveur. Réessaie."
    if reponse.status_code == 401:
        return _traiter_401(reponse)
    return reponse


def post_fichier(chemin: str, nom_fichier: str, octets: bytes, type_mime: str, timeout: float,
                 entetes_supplementaires: dict | None = None,
                 donnees: dict | None = None):
    """POST multipart authentifié (image). Renvoie la réponse ou un message d'erreur (str)."""
    entetes = _en_tetes()
    if entetes_supplementaires:
        entetes.update(entetes_supplementaires)
    try:
        reponse = requests.post(
            f"{API_URL}{chemin}",
            files={"file": (nom_fichier, octets, type_mime)},
            headers=entetes,
            data=donnees,
            timeout=timeout,
        )
    except requests.exceptions.ConnectionError:
        return "Serveur arrêté ou injoignable : vérifie que l'API est lancée."
    except requests.exceptions.Timeout:
        return "Délai dépassé : le serveur met trop de temps à répondre. Réessaie."
    except requests.exceptions.RequestException:
        return "Erreur de communication avec le serveur. Réessaie."
    if reponse.status_code == 401:
        return _traiter_401(reponse)
    return reponse


def post_json_public(chemin: str, donnees: dict):
    """POST /auth/* : public, jamais de jeton envoyé."""
    try:
        return requests.post(f"{API_URL}{chemin}", json=donnees, timeout=API_TIMEOUT)
    except requests.exceptions.RequestException:
        return None


def put_json(chemin: str, donnees: dict):
    """PUT JSON authentifié. Renvoie la réponse ou un message d'erreur (str)."""
    try:
        reponse = requests.put(
            f"{API_URL}{chemin}", json=donnees, headers=_en_tetes(), timeout=API_TIMEOUT,
        )
    except requests.exceptions.RequestException:
        return "Erreur de communication avec le serveur. Réessaie."
    if reponse.status_code == 401:
        return _traiter_401(reponse)
    return reponse


def patch_json(chemin: str, donnees: dict):
    """PATCH JSON authentifié. Renvoie la réponse ou un message d'erreur (str)."""
    try:
        reponse = requests.patch(
            f"{API_URL}{chemin}", json=donnees, headers=_en_tetes(), timeout=API_TIMEOUT,
        )
    except requests.exceptions.RequestException:
        return "Erreur de communication avec le serveur. Réessaie."
    if reponse.status_code == 401:
        return _traiter_401(reponse)
    return reponse
