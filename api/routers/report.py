"""Routeur US17 : rapport d'analyse (PDF), avec la carte de chaleur de l'US9
et le compte rendu rédigé par Gemini."""
import logging
from io import BytesIO

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, Header
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from PIL import Image

import gemini_report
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
    x_gemini_key: str | None = Header(default=None)
   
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

    # Compte rendu Gemini : reçoit la radio ré-encodée, le verdict et la probabilité
    # (jamais le nom du fichier). La clé vient de l'en-tête X-Gemini-Key, sinon de
    # GEMINI_API_KEY. Elle n'est jamais journalisée. Ne lève jamais d'exception.
    texte = await run_in_threadpool(
        gemini_report.generer_compte_rendu,
        resultat["label"],
        resultat["confidence"],
        None,
        image,
        x_gemini_key,
    )

    pdf, analysis_id = build_report(
        image,
        resultat["label"],
        resultat["confidence"],
        carte=carte,
        carte_indisponible=carte is None,
        texte_medecin=texte,
    )
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="rapport_{analysis_id}.pdf"'},
    )