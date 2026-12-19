"""Routeur US6 : analyse de bout en bout.

Contrat de réponse (inchangé depuis le Sprint 1) :
    {"label": "pneumonia" | "normal", "confidence": 0.94}
Si l'utilisateur est connecté (US11), la réponse contient en plus "analysis_id" : l'analyse est
alors enregistrée dans son historique (US13).

Erreurs :
    400 image refusée, 413 fichier trop volumineux, 503 modèle indisponible, 500 erreur interne.
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

import analyses_repo
import model_service
from current_user import get_current_user_optional
from file_validator import validate_file

router = APIRouter(tags=["analyse"])
logger = logging.getLogger("pulmovision")


@router.post("/predict")
async def predict(
    file: UploadFile = File(...),
    utilisateur: Optional[dict] = Depends(get_current_user_optional),
):
    # Validation partagée (US8) : extension, type MIME, taille, contenu réel de l'image.
    data = await validate_file(file)
    try:
        # Le calcul est lourd : on le lance dans un thread pour ne pas bloquer l'API.
        resultat = await run_in_threadpool(model_service.analyser, data)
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
        # La trace reste dans les journaux du serveur, jamais dans la réponse.
        logger.exception("Erreur interne pendant l'analyse")
        raise HTTPException(
            status_code=500,
            detail="Erreur interne. Réessayez plus tard.",
        )

    # Enregistrement de l'analyse (US13) : volontairement HORS du try ci-dessus, pour qu'une
    # erreur de base de données ne soit pas transformée en « erreur interne » d'analyse.
    if utilisateur is not None:
        try:
            analysis_id = await run_in_threadpool(
                analyses_repo.creer, utilisateur["id"], resultat["label"], resultat["confidence"]
            )
            resultat = {**resultat, "analysis_id": analysis_id}
        except Exception:
            logger.exception("Enregistrement de l'analyse impossible")
    return resultat