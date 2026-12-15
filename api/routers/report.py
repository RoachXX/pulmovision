"""Routeur US17 : rapport d'analyse (PDF)."""
from io import BytesIO

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from PIL import Image

import model_service
from report_pdf import build_report

router = APIRouter(tags=["rapport"])


# --- TODO T8.2 (US8) : TEMPORAIRE, à remplacer par la fonction de validation
# --- partagée d'Imane dès qu'elle est fusionnée.
def _valider_et_ouvrir(data: bytes) -> Image.Image:
    try:
        return Image.open(BytesIO(data)).convert("RGB")
    except Exception:
        raise HTTPException(status_code=400, detail="Fichier invalide ou corrompu.")


@router.post("/report")
async def report(file: UploadFile = File(...)):
    data = await file.read()
    image = _valider_et_ouvrir(data)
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