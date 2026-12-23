"""US19 (T19.2) : contenu de la page « Tableau de bord ».

Le module ne dépend pas de app.py : la fonction d'appel à l'API (api_get) est passée en
paramètre, ce qui évite les imports circulaires et limite les conflits de fusion.
"""
from datetime import date

import altair as alt
import streamlit as st

VERT = "#178560"
ROUGE = "#D64545"
ENCRE = "#12332A"
GRIS = "#5B7A70"
BORDURE = "#DCEEE5"
HAUTEUR = 280


def _jour_mois(valeur: str) -> str:
    try:
        return date.fromisoformat(valeur[:10]).strftime("%d/%m")
    except ValueError:
        return valeur


def _habiller(graphique):
    """Style commun : fond blanc, grille discrète, textes lisibles."""
    return (
        graphique.properties(height=HAUTEUR, background="#FFFFFF")
        .configure_view(strokeWidth=0)
        .configure_axis(
            labelColor=GRIS, labelFontSize=12, gridColor=BORDURE,
            domainColor=BORDURE, tickColor=BORDURE, title=None,
        )
        .configure_legend(labelColor=ENCRE, labelFontSize=13, title=None, orient="bottom")
    )


def _graphique_semaines(par_semaine: list):
    valeurs = [
        {"Semaine": _jour_mois(s["debut"]), "Analyses": s["nombre"], "ordre": i}
        for i, s in enumerate(par_semaine)
    ]
    base = alt.Chart(alt.Data(values=valeurs)).encode(
        x=alt.X("Semaine:N", sort=alt.SortField("ordre"),
                axis=alt.Axis(labelAngle=0, labelPadding=8, ticks=False)),
        y=alt.Y("Analyses:Q", axis=alt.Axis(tickMinStep=1, format="d", domain=False),
                scale=alt.Scale(domainMin=0, nice=True)),
        tooltip=[alt.Tooltip("Semaine:N", title="Semaine du"), alt.Tooltip("Analyses:Q")],
    )
    barres = base.mark_bar(size=36, color=VERT, cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
    textes = base.mark_text(dy=-10, fontSize=13, fontWeight="bold", color=ENCRE).encode(
        text="Analyses:Q"
    )
    return _habiller(barres + textes)


def _graphique_repartition(normal: int, pneumonie: int):
    total = normal + pneumonie
    valeurs = [
        {"Résultat": nom, "Analyses": n, "Part": n / total}
        for nom, n in (("Normal", normal), ("Pneumonie", pneumonie))
    ]
    anneau = (
        alt.Chart(alt.Data(values=valeurs))
        .mark_arc(innerRadius=70, outerRadius=110, stroke="#FFFFFF", strokeWidth=3)
        .encode(
            theta=alt.Theta("Analyses:Q"),
            color=alt.Color("Résultat:N",
                            scale=alt.Scale(domain=["Normal", "Pneumonie"], range=[VERT, ROUGE])),
            tooltip=[alt.Tooltip("Résultat:N"), alt.Tooltip("Analyses:Q"),
                     alt.Tooltip("Part:Q", format=".0%")],
        )
    )
    centre = alt.Chart(alt.Data(values=[{"t": str(total)}])).mark_text(
        fontSize=32, fontWeight="bold", color=ENCRE, dy=-6
    ).encode(text="t:N")
    legende_centre = alt.Chart(
        alt.Data(values=[{"t": "analyses" if total > 1 else "analyse"}])
    ).mark_text(fontSize=12, color=GRIS, dy=18).encode(text="t:N")
    return _habiller(anneau + centre + legende_centre)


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

    chiffres = (
        ("Analyses", stats["total"]),
        ("Pneumonies (verdict final)", stats["pneumonies"]),
        ("Verdicts validés", f"{round(stats['part_validee'] * 100)} %"),
    )
    for colonne, (libelle, valeur) in zip(st.columns(3, gap="large"), chiffres):
        with colonne.container(border=True):
            st.metric(libelle, valeur)

    gauche, droite = st.columns(2, gap="large")
    with gauche.container(border=True):
        st.markdown("**Analyses par semaine**")
        st.altair_chart(_graphique_semaines(stats["par_semaine"]), theme=None, width="stretch")
    with droite.container(border=True):
        st.markdown("**Répartition des résultats**")
        st.altair_chart(
            _graphique_repartition(stats["repartition"]["normal"], stats["repartition"]["pneumonia"]),
            theme=None, width="stretch",
        )

    st.caption(
        "Statistiques calculées sur tes analyses enregistrées (verdict final après relecture). "
        "Prototype académique : ne constitue pas un diagnostic."
    )