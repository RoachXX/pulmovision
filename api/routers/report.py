"""Routeur US17 : rapport d'analyse (PDF), avec la carte de chaleur de l'US9."""
import logging
from io import BytesIO

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from PIL import Image

import model_service
from current_user import get_current_user
from file_validator import validate_file
from report_pdf import build_report

router = APIRouter(tags=["rapport"])
logger = logging.getLogger("pulmovision")


@router.post("/report")
async def report(
    file: UploadFile = File(...),
    utilisateur: dict = Depends(get_current_user),
):
    # Même validation que /predict (US8) : lève HTTPException 400 ou 413 si invalide.
    data = await validate_file(file)
    image = Image.open(BytesIO(data)).convert("RGB")
    try:
        # Même analyse que /predict, dans un thread car le calcul est lourd.
        resultat = await run_in_threadpool(model_service.analyser, data)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Image refusée : fichier invalide ou corrompu.",
        )

    # US9 : carte de chaleur ajoutée au rapport. Si son calcul échoue, le rapport est
    # quand même produit, avec la mention « carte non disponible ».
    carte = None
    try:
        png = await run_in_threadpool(model_service.expliquer, data)
        carte = Image.open(BytesIO(png)).convert("RGB")
    except Exception:
        logger.exception("Carte de chaleur indisponible pour le rapport")

    pdf, analysis_id = build_report(
        image,
        resultat["label"],
        resultat["confidence"],
        carte=carte,
        carte_indisponible=carte is None,
    )
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="rapport_{analysis_id}.pdf"'},
    )