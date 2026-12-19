"""US19 : statistiques du tableau de bord (accès aux données de T19.1).

Toutes les valeurs sont calculées à partir des résultats enregistrés (aucune image) et
LIMITÉES à l'utilisateur demandé : un utilisateur ne voit jamais l'activité d'un autre.

Règles de calcul (à valider par la Product Owner) :
- le verdict pris en compte est le verdict FINAL : celui du relecteur si l'analyse a été
  corrigée, sinon celui du modèle ;
- part_validee = analyses validées / total des analyses (0.0 s'il n'y en a aucune) ;
- par_semaine : une entrée par semaine ISO (lundi au dimanche), du premier au dernier lundi,
  les semaines sans analyse comptent 0 pour que le graphique n'ait pas de trou.
"""

from datetime import date, datetime, timedelta

from db import connexion

VERDICTS = ("normal", "pneumonia")


def _lundi(texte: str) -> date:
    """Lundi de la semaine ISO de la date (au format ISO 8601 enregistré par db.maintenant)."""
    jour = datetime.fromisoformat(texte).date()
    return jour - timedelta(days=jour.weekday())


def _par_semaine(dates: list) -> list:
    if not dates:
        return []
    compteur = {}
    for texte in dates:
        lundi = _lundi(texte)
        compteur[lundi] = compteur.get(lundi, 0) + 1
    premier, dernier = min(compteur), max(compteur)
    semaines = []
    lundi = premier
    while lundi <= dernier:
        semaines.append({"debut": lundi.isoformat(), "nombre": compteur.get(lundi, 0)})
        lundi += timedelta(days=7)
    return semaines


def calculer(user_id: int) -> dict:
    """Statistiques de l'utilisateur : totaux, répartition, statuts, analyses par semaine."""
    with connexion() as conn:
        lignes = conn.execute(
            "SELECT label, status, corrected_label, created_at FROM analyses WHERE user_id = ?",
            (user_id,),
        ).fetchall()

    repartition = {verdict: 0 for verdict in VERDICTS}
    statuts = {"pending": 0, "validated": 0, "corrected": 0}
    for ligne in lignes:
        final = ligne["corrected_label"] if ligne["status"] == "corrected" else ligne["label"]
        repartition[final] += 1
        statuts[ligne["status"]] += 1

    total = len(lignes)
    return {
        "total": total,
        "pneumonies": repartition["pneumonia"],
        "repartition": repartition,
        "en_attente": statuts["pending"],
        "validees": statuts["validated"],
        "corrigees": statuts["corrected"],
        "part_validee": statuts["validated"] / total if total else 0.0,
        "par_semaine": _par_semaine([ligne["created_at"] for ligne in lignes]),
    }