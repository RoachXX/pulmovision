"""Routeur US13 : historique des analyses de l'utilisateur connecté."""

from fastapi import APIRouter, Depends, HTTPException, Query
from starlette.concurrency import run_in_threadpool

import analyses_repo
from current_user import get_current_user

router = APIRouter(prefix="/analyses", tags=["historique"])


def _public(analyse: dict) -> dict:
    """Retire l'identifiant interne de l'utilisateur de la réponse."""
    return {cle: valeur for cle, valeur in analyse.items() if cle != "user_id"}


@router.get("")
async def lister_analyses(
    limite: int = Query(100, ge=1, le=500),
    utilisateur: dict = Depends(get_current_user),
):
    analyses = await run_in_threadpool(analyses_repo.lister, utilisateur["id"], limite)
    return [_public(a) for a in analyses]


@router.get("/{analysis_id}")
async def lire_analyse(analysis_id: int, utilisateur: dict = Depends(get_current_user)):
    analyse = await run_in_threadpool(analyses_repo.lire, analysis_id, utilisateur["id"])
    if analyse is None:
        # Même réponse si l'analyse n'existe pas ou appartient à un autre utilisateur.
        raise HTTPException(status_code=404, detail="Analyse introuvable.")
    return _public(analyse)