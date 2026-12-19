"""Routeur US9 : carte de chaleur (Grad-CAM adapté au Vision Transformer).

POST /explain : reçoit une radiographie, renvoie une image PNG (radiographie + carte de chaleur).
La carte montre la zone la plus influente pour le modèle ; ce n'est PAS une localisation
certaine de lésion ni un diagnostic.

Erreurs : 400 image refusée, 413 fichier trop volumineux, 503 modèle indisponible, 500 erreur interne.
L'authentification (US11) s'ajoutera ici avec une seule dépendance sur la route.
"""

import logging

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response

import model_service
from current_user import get_current_user
from file_validator import validate_file

router = APIRouter(tags=["explicabilité"])
logger = logging.getLogger("pulmovision")


@router.post("/explain")
async def explain(
    file: UploadFile = File(...),
    utilisateur: dict = Depends(get_current_user),
):
    # Même validation que /predict et /report (US8) : lève 400 ou 413 si invalide.
    data = await validate_file(file)
    try:
        png = await run_in_threadpool(model_service.expliquer, data)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Image refusée : fichier invalide ou corrompu.",
        )
    except model_service.ModeleIndisponible:
        raise HTTPException(
            status_code=503,
            detail="Service d'analyse temporairement indisponible.",
        )
    except Exception:
        logger.exception("Erreur interne pendant la carte de chaleur")
        raise HTTPException(
            status_code=500,
            detail="Erreur interne. Réessayez plus tard.",
        )
    return Response(
        content=png,
        media_type="image/png",
        headers={"Cache-Control": "no-store"},
    )