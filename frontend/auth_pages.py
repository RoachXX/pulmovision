"""Pages publiques Accueil / Connexion / Inscription (US11).

Leur style (maquettes landing page et connexion) est dans `style_pv.py`.
"""

import re
import time
from contextlib import contextmanager, nullcontext

import streamlit as st

import api_client
import style_pv
from ui_commun import esc


def _aller(page: str, mode: str | None = None) -> None:
    st.session_state["page"] = page
    st.session_state.pop("message", None)
    st.session_state.pop("oubli", None)
    st.session_state.pop("reset_jeton", None)
    if mode:
        st.session_state["auth_mode"] = mode
    st.rerun()


def _basculer(mode: str) -> None:
    st.session_state["auth_mode_suivant"] = mode


def _ouvrir_oubli(ouvert: bool) -> None:
    st.session_state["oubli"] = ouvert
    if not ouvert:
        st.session_state.pop("reset_jeton", None)
        st.session_state["auth_mode_suivant"] = "connexion"


def _detail(reponse) -> str:
    """Message d'erreur de l'API, sans jamais réafficher la saisie."""
    if reponse.status_code == 429:
        return "Trop de requêtes. Réessaie dans un instant."
    try:
        detail = reponse.json().get("detail")
    except Exception:
        detail = None
    return detail if isinstance(detail, str) else "Saisie invalide."


def _lien_retour() -> None:
    with st.container(key="auth_bascule"):
        st.button("Retour à la connexion", key="auth_retour_connexion",
                  on_click=_ouvrir_oubli, args=(False,))


def _formulaire_demande() -> None:
    """Mot de passe oublié : étape 1, saisir l'adresse e-mail."""
    st.html('<div class="pva-h2">Mot de passe oublié</div>'
            '<div class="pva-sous">Saisissez votre adresse e-mail pour recevoir un lien.</div>')
    email = st.text_input("Adresse e-mail", key="auth_email",
                          placeholder="Adresse e-mail", label_visibility="collapsed")
    if st.button("Envoyer le lien", type="primary", width="stretch", key="auth_submit"):
        reponse = api_client.post_json_public("/auth/forgot-password", {"email": email})
        if reponse is None:
            st.error("L'API est injoignable. Vérifie qu'elle est lancée.")
        elif reponse.status_code == 200:
            st.html(f'<div class="pva-message">{esc(reponse.json()["message"])} '
                    "Mode démo : le lien s'affiche dans le terminal de l'API.</div>")
        else:
            st.error(_detail(reponse))
    _lien_retour()


def _formulaire_nouveau() -> None:
    """Mot de passe oublié : étape 2, choisir le nouveau mot de passe."""
    st.html('<div class="pva-h2">Nouveau mot de passe</div>'
            '<div class="pva-sous">8 caractères minimum.</div>')
    password = st.text_input("Nouveau mot de passe", type="password", key="reset_password",
                             placeholder="Nouveau mot de passe", label_visibility="collapsed")
    confirmation = st.text_input("Confirmer le mot de passe", type="password",
                                 key="reset_confirmation",
                                 placeholder="Confirmer le mot de passe",
                                 label_visibility="collapsed")
    if st.button("Changer le mot de passe", type="primary", width="stretch", key="auth_submit"):
        if password != confirmation:
            st.error("Les deux mots de passe sont différents.")
        elif len(password) < 8:
            st.error("Le mot de passe doit contenir au moins 8 caractères.")
        else:
            reponse = api_client.post_json_public(
                "/auth/reset-password",
                {"token": st.session_state.get("reset_jeton", ""), "password": password},
            )
            if reponse is None:
                st.error("L'API est injoignable. Vérifie qu'elle est lancée.")
            elif reponse.status_code == 200:
                st.session_state.pop("reset_password", None)
                st.session_state.pop("reset_confirmation", None)
                _ouvrir_oubli(False)
                st.session_state["message"] = "Mot de passe modifié. Connecte-toi."
                st.rerun()
            else:
                st.error(_detail(reponse))
    _lien_retour()


def page_accueil() -> None:
    """Accueil publique (landing page), affichée avant la connexion."""
    style_pv.landing()


def page_auth() -> None:
    """Connexion / inscription ; stocke le jeton dans st.session_state['jeton']."""
    style_pv.theme_auth()

    retour, marque = st.columns(2, vertical_alignment="center")
    with retour:
        if st.button("Retour à l’accueil", icon=":material/arrow_back:", key="auth_retour"):
            _aller("accueil")
    with marque:
        style_pv.marque_auth(petite=True)

    gauche, droite = st.columns([1.05, 1], gap="large")
    inscription = st.session_state.get("auth_mode_suivant", st.session_state.get("auth_mode")) == "inscription"
    with gauche:
        style_pv.presentation_auth("Bienvenue dans" if inscription else "Bon retour sur")
    with droite:
        with st.container(key="auth_carte"):
            if st.session_state.get("reset_jeton"):
                _formulaire_nouveau()
            elif st.session_state.get("oubli"):
                _formulaire_demande()
            else:
                _formulaire()

    st.html('<div class="pva-pied">PulmoVision — aide à la détection de pneumonie</div>')


def _erreur_saisie(inscription: bool, email: str, password: str, confirmation: str | None) -> str | None:
    """Message précis pour la première erreur de saisie, ou None si tout est correct."""
    if not email.strip():
        return "Saisissez votre adresse e-mail."
    if not password:
        return "Saisissez votre mot de passe."
    if not inscription:
        return None
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
        return "Adresse e-mail invalide (exemple : nom@domaine.com)."
    if len(password) < 8:
        return "Le mot de passe doit contenir au moins 8 caractères."
    if not confirmation:
        return "Confirmez votre mot de passe."
    if password != confirmation:
        return "Les deux mots de passe sont différents."
    return None


@contextmanager
def _attente(texte: str):
    """Cercle qui tourne pendant l'appel à l'API, visible au moins 0,8 s."""
    zone = st.empty()
    zone.html(f'<div class="pva-attente" role="status"><span></span>{texte}</div>')
    debut = time.monotonic()
    try:
        yield
        time.sleep(max(0.0, 0.8 - (time.monotonic() - debut)))
    finally:
        zone.empty()


def _formulaire() -> None:
    zone_titre = st.empty()
    message = st.session_state.get("message")
    if message:
        st.html(f'<div class="pva-message">{esc(message)}</div>')
        st.session_state.pop("message", None)

    # Le mode doit être changé avant la création du sélecteur.
    if "auth_mode_suivant" in st.session_state:
        st.session_state["auth_mode"] = st.session_state.pop("auth_mode_suivant")
    st.session_state.setdefault("auth_mode", "connexion")
    mode = st.segmented_control(
        "Accès",
        ["connexion", "inscription"],
        format_func=str.capitalize,
        width="stretch",
        key="auth_mode",
        label_visibility="collapsed",
    )
    titre, sous_titre = (
        ("Se connecter", "Retrouvez votre espace PulmoVision en un instant.")
        if mode == "connexion"
        else ("Créer votre compte", "Quelques instants suffisent pour rejoindre PulmoVision.")
    )
    zone_titre.html(f'<div class="pva-h2">{titre}</div><div class="pva-sous">{sous_titre}</div>')
    # À l'inscription, un formulaire envoie tous les champs d'un coup : sans lui, la saisie se perd
    # quand on passe d'un mot de passe à l'autre avec la touche Tab.
    inscription = mode == "inscription"
    cadre = st.form("auth_formulaire", border=False) if inscription else nullcontext()
    bouton = st.form_submit_button if inscription else st.button
    with cadre:
        if mode == "inscription":
            # Enregistrés avec le compte pour être affichés dans l'espace médecin.
            st.text_input("Nom", key="auth_nom", autocomplete="off",
                          placeholder="Nom", label_visibility="collapsed")
            st.text_input("Prénom", key="auth_prenom", autocomplete="off",
                          placeholder="Prénom", label_visibility="collapsed")
        email = st.text_input("Adresse e-mail", key="auth_email",
                              autocomplete="off" if inscription else "email",
                              placeholder="Adresse e-mail", label_visibility="collapsed")
        password = st.text_input("Mot de passe", type="password", key="auth_password",
                                 placeholder="Mot de passe", label_visibility="collapsed")
        confirmation = None
        if mode == "inscription":
            confirmation = st.text_input("Confirmer le mot de passe", type="password",
                                         key="auth_password_confirm",
                                         placeholder="Confirmer le mot de passe",
                                         label_visibility="collapsed")
        if mode == "connexion":
            with st.container(key="auth_oubli"):
                st.button("Mot de passe oublié ?", key="auth_lien_oubli",
                          on_click=_ouvrir_oubli, args=(True,))
        envoye = bouton(
            "Créer un compte" if inscription else "Se connecter",
            type="primary",
            width="stretch",
            key="auth_submit",
        )

    if envoye:
        erreur = _erreur_saisie(inscription, email, password, confirmation)
        # Le prénom et le nom sont affichés dans l'espace médecin : obligatoires à l'inscription.
        if inscription and not (st.session_state.get("auth_nom", "").strip()
                                and st.session_state.get("auth_prenom", "").strip()):
            erreur = "Saisissez votre nom et votre prénom."
        if erreur:
            st.error(erreur)
        else:
            donnees = {"email": email, "password": password}
            if inscription:
                donnees["nom"] = st.session_state.get("auth_nom", "").strip()
                donnees["prenom"] = st.session_state.get("auth_prenom", "").strip()
            chemin = "/auth/login" if mode == "connexion" else "/auth/register"
            try:
                with _attente("Création du compte…" if inscription else "Connexion…"):
                    reponse = api_client.post_json_public(chemin, donnees)
                if reponse is None:
                    st.error("L'API est injoignable. Vérifie qu'elle est lancée.")
                elif reponse.status_code in (200, 201):
                    if mode == "connexion":
                        st.session_state["jeton"] = reponse.json()["access_token"]
                        st.session_state["utilisateur_email"] = email
                        st.session_state["prenom"] = reponse.json().get("prenom", "")
                        st.session_state["nom"] = reponse.json().get("nom", "")
                        st.session_state["page"] = "analyse"
                        st.rerun()
                    else:
                        st.session_state["message"] = "Compte créé. Connecte-toi maintenant."
                        st.session_state["auth_mode_suivant"] = "connexion"
                        st.rerun()
                elif reponse.status_code == 429:
                    st.error("Trop de requêtes. Réessaie dans un instant.")
                else:
                    try:
                        detail = reponse.json().get("detail", "Opération impossible.")
                    except Exception:
                        detail = "Opération impossible."
                    # Une erreur de validation est une liste qui contient la saisie : ne pas l'afficher.
                    if not isinstance(detail, str):
                        detail = ("Saisie invalide : vérifie l'e-mail et le mot de passe "
                                  "(8 caractères minimum).")
                    st.error(detail)
            finally:
                st.session_state.pop("auth_password", None)
                st.session_state.pop("auth_password_confirm", None)

    question, lien = (
        ("Pas encore de compte ?", "Créer un compte")
        if mode == "connexion"
        else ("Vous avez déjà un compte ?", "Se connecter")
    )
    st.html(f'<div class="pva-question">{question}</div>')
    with st.container(key="auth_bascule"):
        # Même mécanisme qu'après une inscription : le mode change au prochain passage.
        st.button(lien, key="auth_lien", on_click=_basculer,
                  args=("inscription" if mode == "connexion" else "connexion",))
    st.html('<div class="pva-note">PulmoVision est un outil d’aide à la lecture : '
            "il ne remplace pas un avis médical.</div>")
