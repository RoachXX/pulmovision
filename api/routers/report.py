"""Routeur US17 : rapport d'analyse (PDF).

Ce fichier appartient au propriétaire de l'US17. Il réserve pour l'instant le chemin
POST /report, afin que les autres fonctionnalités (limitation des requêtes, tests)
puissent déjà s'y appuyer. L'implémentation réelle remplace la ligne HTTPException.
"""

from fastapi import APIRouter, File, HTTPException, UploadFile

router = APIRouter(tags=["rapport"])


@router.post("/report")
async def report(file: UploadFile = File(...)):
    raise HTTPException(status_code=501, detail="Rapport non implémenté pour le moment (US17).")
