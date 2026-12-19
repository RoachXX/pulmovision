"""US18 : valider ou corriger le verdict du modèle (accès aux données de T18.1).

Le verdict d'origine (colonne label) n'est jamais modifié : une correction est
enregistrée dans corrected_label, avec le statut « corrected » et la date de la décision.
Seul le propriétaire d'une analyse peut la valider ou la corriger : pour tout autre
utilisateur, l'analyse est traitée comme introuvable (le routeur répond 404).
"""

from db import connexion, maintenant

VERDICTS = {"normal", "pneumonia"}


class AnalyseIntrouvable(Exception):
    """L'analyse n'existe pas ou n'appartient pas à l'utilisateur."""


class DecisionInvalide(ValueError):
    """La décision demandée n'est pas acceptable (verdict inconnu ou identique à celui du modèle)."""


def _reviser(analyse_id: int, user_id: int, statut: str, verdict_corrige: str | None) -> dict:
    with connexion() as conn:
        analyse = conn.execute(
            "SELECT id, label FROM analyses WHERE id = ? AND user_id = ?",
            (analyse_id, user_id),
        ).fetchone()
        if analyse is None:
            raise AnalyseIntrouvable()
        if statut == "corrected":
            if verdict_corrige not in VERDICTS:
                raise DecisionInvalide("Verdict corrigé invalide.")
            if verdict_corrige == analyse["label"]:
                raise DecisionInvalide("Le verdict corrigé doit différer de celui du modèle.")
        conn.execute(
            "UPDATE analyses SET status = ?, corrected_label = ?, reviewed_at = ? "
            "WHERE id = ? AND user_id = ?",
            (statut, verdict_corrige, maintenant(), analyse_id, user_id),
        )
        ligne = conn.execute("SELECT * FROM analyses WHERE id = ?", (analyse_id,)).fetchone()
        return dict(ligne)


def valider_analyse(analyse_id: int, user_id: int) -> dict:
    """Le relecteur confirme le verdict du modèle."""
    return _reviser(analyse_id, user_id, "validated", None)


def corriger_analyse(analyse_id: int, user_id: int, verdict_corrige: str) -> dict:
    """Le relecteur indique la bonne classe."""
    return _reviser(analyse_id, user_id, "corrected", verdict_corrige)