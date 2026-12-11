"""Routeur US6 : analyse de bout en bout.

Ce fichier appartient au propriétaire de l'US6. Pour l'instant, il contient l'endpoint
FACTICE du Sprint 1 (réponse fixe) : il est à remplacer par l'inférence réelle.
Le contrat de réponse ne doit pas changer :
    {"label": "pneumonia" | "normal", "confidence": 0.94}
"""

from fastapi import APIRouter, File, HTTPException, UploadFile

router = APIRouter(tags=["analyse"])

ALLOWED_TYPES = {"image/png", "image/jpeg"}


@router.post("/predict")
async def predict(file: UploadFile = File(...)):
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Format non supporté : utilisez une image PNG, JPG ou JPEG.",
        )
    # Réponse fixe : aucune analyse n'est réalisée à ce stade.
    return {"label": "pneumonia", "confidence": 0.94}
