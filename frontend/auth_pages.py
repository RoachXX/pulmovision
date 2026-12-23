"""Pages publiques Accueil / Connexion / Inscription (US11).

Elles réutilisent le CSS et les blocs de `ui_commun.py` (une seule source de style).
"""

import streamlit as st

import api_client
from ui_commun import bloc_avertissement, bloc_footer, bloc_hero, bloc_topnav, esc, html


def _aller(page: str, mode: str | None = None) -> None:
    st.session_state["page"] = page
    st.session_state.pop("message", None)
    if mode:
        st.session_state["auth_mode"] = mode
    st.rerun()


def page_accueil() -> None:
    """Accueil publique, affichée avant la connexion."""
    st.markdown(bloc_topnav("Accueil"), unsafe_allow_html=True)
    st.markdown(bloc_hero(), unsafe_allow_html=True)

    st.markdown(
        html("""
        <div class="pv-steps">
          <div class="pv-step active"><b>1</b>Analyse par IA</div>
          <div class="pv-step active"><b>2</b>Carte de chaleur</div>
          <div class="pv-step active"><b>3</b>Historique et tableau de bord</div>
        </div>
        """),
        unsafe_allow_html=True,
    )
    st.markdown('<div style="height: 1.5rem"></div>', unsafe_allow_html=True)
    col1, col2 = st.columns(2, gap="large")
    with col1:
        if st.button("Se connecter", type="primary", width="stretch", key="accueil_login"):
            _aller("auth", "connexion")
    with col2:
        if st.button("Créer un compte", width="stretch", key="accueil_register"):
            _aller("auth", "inscription")

    st.markdown(bloc_avertissement(), unsafe_allow_html=True)
    st.markdown(bloc_footer(), unsafe_allow_html=True)


def page_auth() -> None:
    """Connexion / inscription ; stocke le jeton dans st.session_state['jeton']."""
    st.markdown(bloc_topnav("Connexion"), unsafe_allow_html=True)

    message = st.session_state.get("message")
    if message:
        st.markdown(f'<div class="pv-soon">{esc(message)}</div>', unsafe_allow_html=True)
        st.session_state.pop("message", None)

    # Le mode doit être changé avant la création du sélecteur.
    if "auth_mode_suivant" in st.session_state:
        st.session_state["auth_mode"] = st.session_state.pop("auth_mode_suivant")
    st.session_state.setdefault("auth_mode", "connexion")
    mode = st.segmented_control(
        "Accès",
        ["connexion", "inscription"],
        key="auth_mode",
        label_visibility="collapsed",
    )
    email = st.text_input("Adresse e-mail", key="auth_email")
    password = st.text_input("Mot de passe", type="password", key="auth_password")

    if st.button(
        "Se connecter" if mode == "connexion" else "Créer un compte",
        type="primary",
        width="stretch",
        key="auth_submit",
    ):
        donnees = {"email": email, "password": password}
        chemin = "/auth/login" if mode == "connexion" else "/auth/register"
        try:
            reponse = api_client.post_json_public(chemin, donnees)
            if reponse is None:
                st.error("L'API est injoignable. Vérifie qu'elle est lancée.")
            elif reponse.status_code in (200, 201):
                if mode == "connexion":
                    st.session_state["jeton"] = reponse.json()["access_token"]
                    st.session_state["utilisateur_email"] = email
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

    st.markdown(bloc_footer(), unsafe_allow_html=True)