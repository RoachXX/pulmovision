"""Paramètres dans la barre latérale : un bouton ouvre une fenêtre modale pour la clé Gemini.

La clé est gardée en session Streamlit uniquement, jamais enregistrée sur disque.
"""
import streamlit as st

AVIS_ENVOI = ("Avec une clé active, la radiographie est envoyée à Google (API Gemini) pour rédiger "
              "le compte rendu. PulmoVision ne la conserve pas, mais elle quitte ton ordinateur : "
              "radios de test uniquement.")


@st.dialog("Paramètres")
def _fenetre_parametres() -> None:
    st.markdown("**Clé API Gemini**")
    st.warning(AVIS_ENVOI)
    st.caption("Utilisée pour rédiger le compte rendu du rapport PDF. "
               "Conservée uniquement pendant cette session.")
    saisie = st.text_input(
        "Clé API Gemini",
        value=st.session_state.get("gemini_cle", ""),
        type="password",
        label_visibility="collapsed",
        placeholder="Colle ta clé ici",
    )
    col_ok, col_suppr = st.columns(2)
    if col_ok.button("Enregistrer", type="primary", width="stretch"):
        st.session_state["gemini_cle"] = saisie.strip()
        st.rerun()
    if col_suppr.button("Supprimer la clé", width="stretch"):
        st.session_state["gemini_cle"] = ""
        st.rerun()
    if st.session_state.get("gemini_cle"):
        st.success("Une clé est active pour cette session.")
    else:
        st.info("Aucune clé : le rapport sera généré sans compte rendu.")


def afficher_parametres() -> None:
    """À appeler dans `with st.sidebar:` : bouton qui ouvre la modale."""
    if st.button("Paramètres", key="nav_parametres", icon=":material/settings:",
                 width="stretch"):
        _fenetre_parametres()


def afficher_avis_envoi() -> None:
    """Rappel à afficher près du bouton d'export quand une clé est saisie."""
    if st.session_state.get("gemini_cle", "").strip():
        st.warning(AVIS_ENVOI, icon=":material/cloud_upload:")


def entetes_gemini() -> dict:
    """En-têtes à ajouter à l'appel POST /report."""
    cle = st.session_state.get("gemini_cle", "").strip()
    return {"X-Gemini-Key": cle} if cle else {}