"""US18 : valider ou corriger le verdict depuis la page d'analyse."""
import streamlit as st

import api_client

VERDICTS = {"normal": "Normal", "pneumonia": "Pneumonie"}
STATUTS = {"pending": "En attente", "validated": "Validée", "corrected": "Corrigée"}


def donnees_rapport(cle: str) -> dict | None:
    """Identifiant de l'analyse affichée, à envoyer avec POST /report."""
    analyse = st.session_state.get("analyse")
    if not analyse or analyse["cle"] != cle:
        return None
    analyse_id = analyse["res"].get("analysis_id")
    return None if analyse_id is None else {"analysis_id": analyse_id}


def _envoyer(analyse: dict, corps: dict) -> None:
    r = api_client.patch_json(f"/analyses/{analyse['res']['analysis_id']}/review", corps)
    if isinstance(r, str):
        st.error(r)
    elif r.status_code == 200:
        analyse["relecture"] = r.json()
        st.session_state.pop("rapport", None)  # l'ancien PDF n'est plus à jour
        st.rerun()
    elif r.status_code in (404, 422):
        st.error(r.json().get("detail", "Décision refusée."))
    else:
        st.error("La décision n'a pas pu être enregistrée.")


def section_relecture(analyse: dict) -> None:
    """Statut et boutons « Valider » / « Corriger »."""
    if analyse["res"].get("analysis_id") is None:
        st.caption("Analyse non enregistrée : relecture indisponible.")
        return

    relecture = analyse.get("relecture") or {}
    texte = f"Statut : **{STATUTS[relecture.get('status', 'pending')]}**"
    if relecture.get("corrected_label"):
        texte += f" (verdict du relecteur : {VERDICTS[relecture['corrected_label']]})"
    st.markdown(texte)

    autres = [v for v in VERDICTS if v != analyse["res"]["label"]]
    choix = st.selectbox("Bonne classe en cas de correction", autres,
                         format_func=VERDICTS.get, key="classe_corrigee")
    col_valider, col_corriger = st.columns(2)
    if col_valider.button("Valider", key="valider_verdict", width="stretch"):
        _envoyer(analyse, {"decision": "validate"})
    if col_corriger.button("Corriger", key="corriger_verdict", width="stretch"):
        _envoyer(analyse, {"decision": "correct", "corrected_label": choix})
