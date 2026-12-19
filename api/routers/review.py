"""Routeur US18 : valider ou corriger le verdict du modèle.

    PATCH /analyses/{id}/review
    {"decision": "validate"}
    {"decision": "correct", "corrected_label": "normal" | "pneumonia"}

Réponse 200 : l'analyse mise à jour (id, created_at, label, confidence, status,
corrected_label, reviewed_at). Le verdict d'origine (label) n'est jamais modifié.
Erreurs : 401 non connecté, 404 analyse introuvable ou appartenant à un autre
utilisateur, 422 décision invalide.
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from current_user import get_current_user
from review_service import (
    AnalyseIntrouvable,
    DecisionInvalide,
    corriger_analyse,
    valider_analyse,
)

router = APIRouter(tags=["relecture"])


class Decision(BaseModel):
    decision: Literal["validate", "correct"]
    corrected_label: Literal["normal", "pneumonia"] | None = None


CHAMPS_PUBLICS = ("id", "created_at", "label", "confidence", "status", "corrected_label", "reviewed_at")


@router.patch("/analyses/{analyse_id}/review")
def relire_analyse(
    analyse_id: int,
    corps: Decision,
    utilisateur: dict = Depends(get_current_user),
):
    user_id = utilisateur["id"]
    try:
        if corps.decision == "validate":
            if corps.corrected_label is not None:
                raise DecisionInvalide("Un verdict corrigé n'est accepté que pour une correction.")
            analyse = valider_analyse(analyse_id, user_id)
        else:
            analyse = corriger_analyse(analyse_id, user_id, corps.corrected_label)
    except AnalyseIntrouvable:
        raise HTTPException(status_code=404, detail="Analyse introuvable.")
    except DecisionInvalide as erreur:
        raise HTTPException(status_code=422, detail=str(erreur))
    return {champ: analyse[champ] for champ in CHAMPS_PUBLICS}