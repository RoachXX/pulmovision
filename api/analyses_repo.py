"""Fonctions d'accès aux analyses (Sprint 3, tâche T13.1).

Ce module est utilisé par :
- l'US13 (enregistrement et historique) : creer, lister, lire ;
- l'US18 (valider ou corriger) et l'US19 (tableau de bord), qui ajouteront leurs propres
  fonctions (mise à jour du statut, statistiques) dans leurs fichiers ou à la suite de celui-ci.

Règles :
- requêtes SQL paramétrées uniquement ;
- toute lecture est LIMITÉE à l'utilisateur propriétaire : un utilisateur ne voit jamais les
  analyses d'un autre ;
- aucune image n'est enregistrée, seulement le verdict, la probabilité et des dates.
"""

from db import connexion, maintenant

LABELS_VALIDES = {"normal", "pneumonia"}
LIMITE_MAX = 500


def _confiance_valide(valeur) -> bool:
    return (
        isinstance(valeur, (int, float))
        and not isinstance(valeur, bool)
        and 0 <= valeur <= 1  # faux pour NaN
    )


def creer(user_id: int, label: str, confidence: float) -> int:
    """Enregistre une analyse (statut « en attente ») et renvoie son identifiant."""
    if label not in LABELS_VALIDES:
        raise ValueError("Verdict invalide : « normal » ou « pneumonia » attendu.")
    if not _confiance_valide(confidence):
        raise ValueError("Probabilité invalide : nombre entre 0 et 1 attendu.")
    with connexion() as conn:
        curseur = conn.execute(
            "INSERT INTO analyses (user_id, created_at, label, confidence) VALUES (?, ?, ?, ?)",
            (user_id, maintenant(), label, float(confidence)),
        )
        return curseur.lastrowid


def lister(user_id: int, limite: int = 100) -> list:
    """Analyses de l'utilisateur, de la plus récente à la plus ancienne."""
    limite = max(1, min(int(limite), LIMITE_MAX))
    with connexion() as conn:
        lignes = conn.execute(
            "SELECT * FROM analyses WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
            (user_id, limite),
        ).fetchall()
    return [dict(ligne) for ligne in lignes]


def lire(analysis_id: int, user_id: int):
    """Une analyse de l'utilisateur, ou None si elle n'existe pas OU appartient à un autre.

    Les deux cas sont volontairement indiscernables : l'API répondra 404 dans les deux cas,
    pour ne pas révéler l'existence des analyses d'autrui.
    """
    with connexion() as conn:
        ligne = conn.execute(
            "SELECT * FROM analyses WHERE id = ? AND user_id = ?",
            (analysis_id, user_id),
        ).fetchone()
    return dict(ligne) if ligne else None
