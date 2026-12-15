"""Routeur US17 : rapport d'analyse (PDF)."""
from io import BytesIO

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from PIL import Image

import model_service
from file_validator import validate_file
from report_pdf import build_report

router = APIRouter(tags=["rapport"])


@router.post("/report")
async def report(file: UploadFile = File(...)):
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
    pdf, analysis_id = build_report(image, resultat["label"], resultat["confidence"])
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="rapport_{analysis_id}.pdf"'},
    )