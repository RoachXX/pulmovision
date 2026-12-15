"""Routeur US17 : rapport d'analyse (PDF)."""
from io import BytesIO

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response
from PIL import Image

from report_pdf import build_report

router = APIRouter(tags=["rapport"])


# --- TEMPORAIRE : à remplacer par les fonctions partagées d'Imane (US8) et de
# --- Fatimaezzahra (US6) dès qu'elles sont fusionnées.
def _valider_et_ouvrir(data: bytes) -> Image.Image:
    try:
        return Image.open(BytesIO(data)).convert("RGB")
    except Exception:
        raise HTTPException(status_code=400, detail="Fichier invalide ou corrompu.")


def _analyser(image: Image.Image) -> dict:
    return {"label": "pneumonia", "confidence": 0.94}  # valeur factice


@router.post("/report")
async def report(file: UploadFile = File(...)):
    data = await file.read()
    image = _valider_et_ouvrir(data)
    resultat = _analyser(image)
    pdf, analysis_id = build_report(image, resultat["label"], resultat["confidence"])
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="rapport_{analysis_id}.pdf"'},
    )