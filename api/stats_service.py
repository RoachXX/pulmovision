"""US19 : statistiques du tableau de bord (accès aux données de T19.1).

Toutes les valeurs sont calculées à partir des résultats enregistrés (aucune image) et
LIMITÉES à l'utilisateur demandé : un utilisateur ne voit jamais l'activité d'un autre.

Règles de calcul (à valider par la Product Owner) :
- le verdict pris en compte est le verdict FINAL : celui du relecteur si l'analyse a été
  corrigée, sinon celui du modèle ;
- part_validee = analyses validées / total des analyses (0.0 s'il n'y en a aucune) ;
- par_semaine : une entrée par semaine ISO (lundi au dimanche), du premier au dernier lundi,
  les semaines sans analyse comptent 0 pour que le graphique n'ait pas de trou ;
- detail_jours : une entrée par jour (UTC), les jours sans analyse comptent 0 ; sur la
  période demandée, sinon du premier au dernier jour avec analyse.
"""

from datetime import date, datetime, timedelta, timezone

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


def _par_jour(finals: dict, jours: int | None) -> list:
    """finals : {verdict: [dates ISO]} -> une entrée par jour, avec le détail par verdict."""
    compteur = {}
    for verdict, dates in finals.items():
        for texte in dates:
            jour = datetime.fromisoformat(texte).date()
            compteur.setdefault(jour, dict.fromkeys(VERDICTS, 0))[verdict] += 1
    if not compteur:
        return []
    if jours is None:
        jour, dernier = min(compteur), max(compteur)
    else:
        dernier = datetime.now(timezone.utc).date()
        jour = dernier - timedelta(days=jours - 1)
    detail = []
    while jour <= dernier:
        detail.append({"debut": jour.isoformat(), **compteur.get(jour, dict.fromkeys(VERDICTS, 0))})
        jour += timedelta(days=1)
    return detail


def calculer(user_id: int, jours: int | None = None) -> dict:
    """Statistiques de l'utilisateur : totaux, répartition, statuts, analyses par semaine.

    jours limite le calcul aux N derniers jours (aujourd'hui compris) ; None : tout.
    """
    with connexion() as conn:
        lignes = conn.execute(
            "SELECT label, confidence, status, corrected_label, created_at FROM analyses WHERE user_id = ?",
            (user_id,),
        ).fetchall()

    if jours is not None:
        debut = datetime.now(timezone.utc).date() - timedelta(days=jours - 1)
        lignes = [l for l in lignes if datetime.fromisoformat(l["created_at"]).date() >= debut]

    repartition = {verdict: 0 for verdict in VERDICTS}
    statuts = {"pending": 0, "validated": 0, "corrected": 0}
    for ligne in lignes:
        final = ligne["corrected_label"] if ligne["status"] == "corrected" else ligne["label"]
        repartition[final] += 1
        statuts[ligne["status"]] += 1

    total = len(lignes)
    finals = {verdict: [] for verdict in VERDICTS}
    for ligne in lignes:
        final = ligne["corrected_label"] if ligne["status"] == "corrected" else ligne["label"]
        finals[final].append(ligne["created_at"])
    par_verdict = {v: {s["debut"]: s["nombre"] for s in _par_semaine(finals[v])} for v in VERDICTS}
    semaines = _par_semaine([ligne["created_at"] for ligne in lignes])
    return {
        "total": total,
        "pneumonies": repartition["pneumonia"],
        "repartition": repartition,
        "en_attente": statuts["pending"],
        "validees": statuts["validated"],
        "corrigees": statuts["corrected"],
        "part_validee": statuts["validated"] / total if total else 0.0,
        "par_semaine": semaines,
        "detail_semaines": [
            {"debut": s["debut"], **{v: par_verdict[v].get(s["debut"], 0) for v in VERDICTS}}
            for s in semaines
        ],
        "detail_jours": _par_jour(finals, jours),
        "proba_moyenne": sum(l["confidence"] for l in lignes) / total if total else 0.0,
    }