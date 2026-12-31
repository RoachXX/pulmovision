"""Routeur US19 : statistiques du tableau de bord de l'utilisateur connecté.

    GET /stats            (toutes les analyses)
    GET /stats?jours=7    (les 7 derniers jours)

Réponse 200 : total, pneumonies, repartition, en_attente, validees, corrigees,
part_validee (0 à 1) et par_semaine (liste de {"debut": "AAAA-MM-JJ", "nombre": n}).
Les valeurs ne portent que sur les analyses de l'utilisateur connecté (aucune image).
Erreur : 401 si personne n'est connecté.
"""

from fastapi import APIRouter, Depends, Query
from starlette.concurrency import run_in_threadpool

import stats_service
from current_user import get_current_user

router = APIRouter(tags=["tableau de bord"])


@router.get("/stats")
async def statistiques(
    jours: int | None = Query(None, ge=1, le=3650),
    utilisateur: dict = Depends(get_current_user),
):
    return await run_in_threadpool(stats_service.calculer, utilisateur["id"], jours)