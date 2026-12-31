"""Espace médecin (Analyse, Historique, Tableau de bord, Paramètres).

L'affichage est celui de la maquette HTML (dossier `espace/`). Ce module ne fait que le
relier à l'API : la page envoie une action (analyser, relire, exporter...), on appelle
l'API avec les mêmes contrôles qu'avant, puis on renvoie le résultat à la page.
"""

import base64
import io
import re
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from PIL import Image

import api_client
from page_dashboard import donnees_tableau_de_bord
from page_parametres import AVIS_ENVOI, entetes_gemini
from review_ui import donnees_rapport
from ui_commun import ROLE
from vue_image import vers_rgb

API_TIMEOUT = api_client.API_TIMEOUT
MAX_MB = 10
LABELS_VALIDES = {"normal", "pneumonia"}
FORMATS_VALIDES = {"PNG", "JPEG"}
MAX_PIXELS = 25_000_000
# Nom générique envoyé à l'API : jamais le nom fourni par le client.
EXT = {"image/png": "png", "image/jpeg": "jpg"}

CLE_COMPOSANT = "espace_pv"
_composant = components.declare_component(
    "espace_pulmovision", path=str(Path(__file__).parent / "espace")
)

_CSS_HOTE = """<style>
header[data-testid="stHeader"], [data-testid="stSidebar"], [data-testid="stToolbar"] {display:none !important;}
[data-testid="stMainBlockContainer"] {padding:0 !important; max-width:100% !important;}
iframe[title*="espace_pulmovision"] {position:fixed; inset:0; width:100vw !important; height:100vh !important;
  height:100dvh !important; border:0; z-index:10;}
/* Pas de voile blanc pendant le traitement d'une action (Streamlit estompe les éléments « périmés ») */
.stElementContainer, [data-testid="stElementContainer"], [data-testid="element-container"], [data-stale="true"],
iframe[title*="espace_pulmovision"] {opacity:1 !important; transition:none !important; filter:none !important;}
/* restes de la page de connexion : cachés pendant le chargement de l'espace */
[data-testid="stHorizontalBlock"]:has(.st-key-auth_carte), [data-testid="stHorizontalBlock"]:has(.pva-marque),
.st-key-auth_carte, .st-key-auth_retour, .pva-pied, .pva-marque, .pva-scene, .pva-attente {display:none !important;}
.stApp::before {content:"Chargement de votre espace…"; position:fixed; inset:0; z-index:5; display:flex;
  align-items:center; justify-content:center; background:#020617; color:#c8e4ef; font:600 16px sans-serif;}
</style>"""


# ---------------------------------------------------------------------------
# Appels API (mêmes règles qu'avant)
# ---------------------------------------------------------------------------
def reponse_valide(res) -> bool:
    """Accepte uniquement {"label": "normal" | "pneumonia", "confidence": 0..1}."""
    if not isinstance(res, dict):
        return False
    label = res.get("label")
    conf = res.get("confidence")
    return (
        isinstance(label, str)
        and label in LABELS_VALIDES
        and isinstance(conf, (int, float))
        and not isinstance(conf, bool)
        and 0 <= conf <= 1
    )


def detail_api(reponse, defaut: str) -> str:
    """Motif d'erreur renvoyé par l'API (texte seulement), sinon un message par défaut."""
    try:
        detail = reponse.json().get("detail")
    except Exception:
        return defaut
    return detail if isinstance(detail, str) and detail else defaut


def message_429(r) -> str:
    attente = r.headers.get("Retry-After")
    if attente and attente.isdigit():
        return f"Trop de requêtes. Réessaie dans {attente} secondes."
    return "Trop de requêtes. Réessaie dans un instant."


def _echec(message: str) -> dict:
    return {"ok": False, "message": message}


def _envoyer_image(chemin: str, fichier: dict, timeout: float, **options):
    nom = f"radio.{EXT.get(fichier['mime'], 'png')}"
    return api_client.post_fichier(chemin, nom, fichier["octets"], fichier["mime"], timeout, **options)


def _erreur_image(r) -> str:
    if r.status_code in (400, 413, 415, 422):
        return f"Fichier refusé : {detail_api(r, 'Fichier refusé par le serveur.')}"
    if r.status_code == 429:
        return message_429(r)
    if r.status_code == 503:
        return "Service d'analyse temporairement indisponible. Réessaie plus tard."
    return "Erreur interne du serveur. Réessaie plus tard."


def _lire_fichier(evenement: dict):
    """Contrôle l'image reçue de la page. Renvoie (fichier, None) ou (None, message)."""
    try:
        octets = base64.b64decode(evenement["b64"], validate=True)
        if len(octets) > MAX_MB * 1024 * 1024:
            return None, f"Fichier trop volumineux (maximum {MAX_MB} Mo)."
        Image.open(io.BytesIO(octets)).verify()
        image = Image.open(io.BytesIO(octets))
        # Contrôle du format réel (pas seulement de l'extension)
        if image.format not in FORMATS_VALIDES:
            return None, "Format non supporté : utilise une vraie image PNG ou JPEG."
        if image.width * image.height > MAX_PIXELS:
            return None, "Image trop grande en dimensions."
    except Exception:
        return None, "Fichier invalide ou corrompu."
    mime = "image/png" if image.format == "PNG" else "image/jpeg"
    return {"octets": octets, "mime": mime}, None


def _analyser(evenement: dict) -> dict:
    for cle in ("analyse", "rapport", "carte", "fichier"):
        st.session_state.pop(cle, None)
    fichier, erreur = _lire_fichier(evenement)
    if erreur:
        return _echec(erreur)
    r = _envoyer_image("/predict", fichier, API_TIMEOUT)
    if isinstance(r, str):
        return _echec(r)
    if r.status_code != 200:
        return _echec(_erreur_image(r))
    try:
        res = r.json()
    except ValueError:
        res = None
    if not reponse_valide(res):
        return _echec("Réponse inattendue de l'API : résultat non affiché.")
    cle = evenement["id"]
    st.session_state["fichier"] = fichier
    st.session_state["analyse"] = {"cle": cle, "res": res}
    return {"ok": True, "label": res["label"], "confidence": res["confidence"],
            "analyse_id": res.get("analysis_id")}


def _relire(evenement: dict) -> dict:
    corps = {"decision": evenement.get("decision")}
    if corps["decision"] == "correct":
        corps["corrected_label"] = evenement.get("corrected_label")
    analyse_id = int(evenement["analyse_id"])
    r = api_client.patch_json(f"/analyses/{analyse_id}/review", corps)
    if isinstance(r, str):
        return _echec(r)
    if r.status_code == 200:
        st.session_state.pop("rapport", None)  # l'ancien PDF n'est plus à jour
        message = "Verdict validé" if corps["decision"] == "validate" else "Verdict corrigé"
        return {"ok": True, "message": message, "analyse_id": analyse_id}
    if r.status_code in (404, 422):
        return _echec(detail_api(r, "Décision refusée."))
    return _echec("La décision n'a pas pu être enregistrée.")


def _rapport() -> dict:
    fichier, analyse = st.session_state.get("fichier"), st.session_state.get("analyse")
    if not fichier or not analyse:
        return _echec("Relance l'analyse avant d'exporter le rapport.")
    r = _envoyer_image("/report", fichier, 120, entetes_supplementaires=entetes_gemini(),
                       donnees=donnees_rapport(analyse["cle"]))
    if isinstance(r, str):
        return _echec(r)
    if r.status_code == 200 and r.headers.get("content-type", "").startswith("application/pdf"):
        m = re.search(r'filename="([^"]+)"', r.headers.get("content-disposition", ""))
        return {"ok": True, "pdf": base64.b64encode(r.content).decode(),
                "nom": m.group(1) if m else "rapport_pulmovision.pdf", "message": "Rapport généré"}
    if r.status_code == 429:
        return _echec(message_429(r))
    if r.status_code in (400, 413, 415, 422):
        return _echec(f"Rapport impossible : {detail_api(r, 'Image refusée.')}")
    return _echec("Le rapport n'a pas pu être généré (erreur de l'API).")


def _carte() -> dict:
    fichier = st.session_state.get("fichier")
    if not fichier:
        return _echec("Relance l'analyse avant de générer la carte.")
    r = _envoyer_image("/explain", fichier, API_TIMEOUT)
    if isinstance(r, str):
        return _echec(r)
    if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image/png"):
        return _echec(_erreur_image(r))
    # Radiographie telle que le modèle la reçoit (224 x 224), pour la comparer à la carte.
    original = vers_rgb(fichier["octets"]).resize((224, 224), Image.Resampling.BILINEAR)
    tampon = io.BytesIO()
    original.save(tampon, format="PNG")
    return {"ok": True, "carte": base64.b64encode(r.content).decode(),
            "original": base64.b64encode(tampon.getvalue()).decode()}


def _traiter(evenement: dict) -> None:
    genre = evenement.get("type")
    if genre == "deconnexion":
        api_client.effacer_session_utilisateur()
        st.session_state["page"] = "accueil"
        st.session_state["message"] = "Tu es déconnecté. À bientôt !"
        st.rerun()
    if genre == "cle":
        cle = str(evenement.get("cle", "")).strip()
        st.session_state["gemini_cle"] = cle
        retour = {"ok": True, "message": "Clé activée pour la session" if cle else "Clé supprimée"}
    elif genre == "profil":
        retour = _profil(evenement)
    elif genre == "analyse":
        retour = _analyser(evenement)
    elif genre == "relecture":
        retour = _relire(evenement)
    elif genre == "rapport":
        retour = _rapport()
    elif genre == "carte":
        retour = _carte()
    else:
        return
    st.session_state["retour"] = {"id": evenement["id"], "type": genre, **retour}


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------
def _utilisateur() -> dict:
    """Prénom et nom du compte ; jamais l'adresse e-mail."""
    prenom = st.session_state.get("prenom", "")
    nom = st.session_state.get("nom", "")
    complet = f"{prenom} {nom}".strip()
    initiales = (prenom[:1] + nom[:1]).upper()
    return {"prenom": prenom, "nom_famille": nom, "nom": complet or "Profil à compléter",
            "role": ROLE, "initiales": initiales or "?"}


def _profil(evenement: dict) -> dict:
    prenom = str(evenement.get("prenom", "")).strip()
    nom = str(evenement.get("nom", "")).strip()
    if not prenom or not nom:
        return _echec("Saisissez votre prénom et votre nom.")
    r = api_client.put_json("/auth/profile", {"prenom": prenom, "nom": nom})
    if isinstance(r, str):
        return _echec(r)
    if r.status_code != 200:
        return _echec("Le profil n'a pas pu être enregistré.")
    st.session_state["prenom"], st.session_state["nom"] = prenom, nom
    return {"ok": True, "message": "Profil enregistré"}


def _lire(chemin: str):
    """GET authentifié. Renvoie (données, None) ou (None, message d'erreur)."""
    r = api_client.get(chemin)
    if isinstance(r, str):
        return None, r
    if r.status_code == 200:
        try:
            return r.json(), None
        except ValueError:
            return None, "Réponse inattendue de l'API."
    if r.status_code == 429:
        return None, message_429(r)
    return None, "Impossible de charger les données."


def afficher(vue: str = "analyse") -> None:
    st.markdown(_CSS_HOTE, unsafe_allow_html=True)
    _espace(vue)


# Relance seule toutes les 15 s : les nouvelles analyses apparaissent sans recharger la page.
@st.fragment(run_every="15s")
def _espace(vue: str) -> None:
    evenement = st.session_state.get(CLE_COMPOSANT)
    if isinstance(evenement, dict) and evenement.get("id") != st.session_state.get("evenement"):
        st.session_state["evenement"] = evenement.get("id")
        _traiter(evenement)

    analyses, erreur = _lire("/analyses?limite=500")
    stats, erreur_stats = donnees_tableau_de_bord(_lire)
    _composant(
        etat={
            "vue": {"dashboard": "tableau"}.get(vue, vue),
            "utilisateur": _utilisateur(),
            "analyses": analyses or [],
            "stats": stats,
            "erreur_liste": erreur or erreur_stats,
            "cle_active": bool(st.session_state.get("gemini_cle", "").strip()),
            "avis_envoi": AVIS_ENVOI,
            "retour": st.session_state.get("retour"),
        },
        key=CLE_COMPOSANT,
        default=None,
    )
