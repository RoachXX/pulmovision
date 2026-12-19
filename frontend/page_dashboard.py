"""US19 (T19.2) : contenu de la page « Tableau de bord ».

Le module ne dépend pas de app.py : la fonction d'appel à l'API (api_get) est passée en
paramètre, ce qui évite les imports circulaires et limite les conflits de fusion.
"""

import streamlit as st

COULEUR = "#178560"


def afficher_tableau_de_bord(api_get, jeton: str) -> None:
    """Trois chiffres et deux graphiques, ou un message si aucune analyse n'est enregistrée.

    api_get(chemin, jeton) renvoie (données, None) ou (None, message d'erreur) ; sur un 401,
    elle efface elle-même le jeton de la session.
    """
    stats, erreur = api_get("/stats", jeton)
    if erreur:
        st.error(erreur)
        return
    if not stats or stats.get("total", 0) == 0:
        st.markdown(
            '<div class="pv-soon">Aucune analyse enregistrée pour le moment : '
            "lance une analyse pour alimenter le tableau de bord.</div>",
            unsafe_allow_html=True,
        )
        return

    col1, col2, col3 = st.columns(3)
    col1.metric("Analyses", stats["total"])
    col2.metric("Pneumonies (verdict final)", stats["pneumonies"])
    col3.metric("Verdicts validés", f"{round(stats['part_validee'] * 100)} %")

    gauche, droite = st.columns(2, gap="large")
    with gauche:
        st.subheader("Analyses par semaine")
        st.bar_chart(
            {
                "Semaine du": [s["debut"] for s in stats["par_semaine"]],
                "Analyses": [s["nombre"] for s in stats["par_semaine"]],
            },
            x="Semaine du",
            y="Analyses",
            color=COULEUR,
        )
    with droite:
        st.subheader("Répartition des résultats")
        st.bar_chart(
            {
                "Résultat": ["Normal", "Pneumonie"],
                "Analyses": [stats["repartition"]["normal"], stats["repartition"]["pneumonia"]],
            },
            x="Résultat",
            y="Analyses",
            color=COULEUR,
        )

    st.caption(
        "Statistiques calculées sur tes analyses enregistrées (verdict final après relecture). "
        "Prototype académique : ne constitue pas un diagnostic."
    )