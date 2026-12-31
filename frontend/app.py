import os

import streamlit as st

import api_client
import espace
from ui_commun import CSS, LOGO

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
PAGES = ("analyse", "historique", "dashboard")

st.set_page_config(
    page_title="PulmoVision",
    page_icon=str(LOGO) if LOGO.exists() else "🫁",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(CSS, unsafe_allow_html=True)


# Les liens du pied de page ouvrent une page via ?page=... dans l'adresse.
demande = st.query_params.get("page")
if demande in PAGES:
    st.session_state["page"] = demande
    st.session_state.pop("message", None)
    st.query_params.clear()

# Déconnexion (US11) : le lien du menu profil ouvre ?logout=1 dans l'adresse.
if st.query_params.get("logout"):
    api_client.effacer_session_utilisateur()
    st.session_state["page"] = "accueil"
    st.session_state["message"] = "Tu es déconnecté. À bientôt !"
    st.query_params.clear()

# Mot de passe oublié : le lien reçu ouvre ?reset=<jeton>.
if st.query_params.get("reset"):
    api_client.effacer_session_utilisateur()
    st.session_state["reset_jeton"] = st.query_params.get("reset")
    st.session_state["page"] = "auth"
    st.session_state.pop("message", None)
    st.query_params.clear()

connecte = bool(st.session_state.get("jeton"))

# Sans jeton : accueil public et authentification uniquement, jamais les pages de l'application.
if not connecte:
    page = st.session_state.get("page", "accueil")
    if page not in ("accueil", "auth"):
        page = "accueil"
    if st.query_params.get("page") in ("accueil", "auth"):
        page = st.query_params.get("page")
        # Mémorise la page (et l'onglet) demandés par les liens de la landing page.
        st.session_state["page"] = page
        if st.query_params.get("mode") in ("connexion", "inscription"):
            st.session_state["auth_mode"] = st.query_params.get("mode")
        st.query_params.clear()
    import auth_pages

    if page == "auth":
        auth_pages.page_auth()
    else:
        auth_pages.page_accueil()
    st.stop()

# Utilisateur connecté : l'espace médecin (même affichage que la maquette HTML).
espace.afficher(st.session_state.get("page", "analyse"))
