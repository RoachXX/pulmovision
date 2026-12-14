"""Routeur US6 : analyse de bout en bout.

Contrat de réponse (inchangé depuis le Sprint 1) :
    {"label": "pneumonia" | "normal", "confidence": 0.94}
"""

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

import model_service

router = APIRouter(tags=["analyse"])

ALLOWED_TYPES = {"image/png", "image/jpeg"}


@router.post("/predict")
async def predict(file: UploadFile = File(...)):
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Format non supporté : utilisez une image PNG, JPG ou JPEG.",
        )
    data = await file.read()
    try:
        # Le calcul est lourd : on le lance dans un thread pour ne pas bloquer l'API.
        return await run_in_threadpool(model_service.analyser, data)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Image refusée : fichier invalide ou corrompu.",
        )