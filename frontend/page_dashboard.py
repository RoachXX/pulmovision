"""US19 (T19.2) : données de la page « Tableau de bord ».

L'affichage est dans `espace/` (même rendu que la maquette). Ce module demande les chiffres
à GET /stats : tous les calculs restent dans l'API (stats_service.py).

La fonction d'appel à l'API (api_get) est passée en paramètre, ce qui évite les imports
circulaires.
"""

# Clés = valeurs des boutons de période de la page ; None = toutes les analyses.
PERIODES = {"7": 7, "30": 30, "9999": None}


def donnees_tableau_de_bord(api_get):
    """Renvoie ({période: statistiques}, None) ou (None, message d'erreur).

    api_get(chemin) renvoie (données, None) ou (None, message d'erreur).
    """
    resultat = {}
    for cle, jours in PERIODES.items():
        stats, erreur = api_get("/stats" if jours is None else f"/stats?jours={jours}")
        if erreur:
            return None, erreur
        resultat[cle] = stats
    return resultat, None
