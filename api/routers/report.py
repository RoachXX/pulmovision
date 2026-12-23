"""Routeur US17 : rapport d'analyse (PDF), avec la carte de chaleur de l'US9
et le compte rendu rédigé par Gemini."""
import logging
from datetime import datetime
from io import BytesIO

from fastapi import APIRouter, Form, Depends, File, HTTPException, UploadFile, Header
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from PIL import Image

import analyses_repo
import gemini_report
import model_service
from current_user import get_current_user
from file_validator import validate_file
from report_pdf import build_report

router = APIRouter(tags=["rapport"])
logger = logging.getLogger("pulmovision")

# US18 : ajoutée en tête du compte rendu quand le relecteur a corrigé le verdict.
NOTE_CORRECTION = (
    "Note : ce compte rendu a été rédigé à partir du résultat du modèle, sans tenir compte "
    "de la correction du relecteur. Le verdict final figure dans la conclusion."
)


@router.post("/report")
async def report(
    file: UploadFile = File(...),
    analysis_id: int | None = Form(default=None),
    utilisateur: dict = Depends(get_current_user),
    x_gemini_key: str | None = Header(default=None),
):
    # Même validation que /predict (US8) : lève HTTPException 400 ou 413 si invalide.
    data = await validate_file(file)
    try:
        image = await run_in_threadpool(model_service.lire_image, data)
        # Même analyse que /predict, dans un thread car le calcul est lourd.
        resultat = await run_in_threadpool(model_service.analyser, data)
    except (ValueError, OSError, Image.DecompressionBombError):
        raise HTTPException(
            status_code=400,
            detail="Image refusée : fichier invalide ou corrompu.",
        )
    except model_service.ModeleIndisponible:
        raise HTTPException(
            status_code=503,
            detail="Service d'analyse momentanément indisponible.",
        )

    # US18 : reprendre le statut de l'analyse enregistrée (propriétaire uniquement).
    relecture = {}
    statut = None
    if analysis_id is not None:
        analyse = await run_in_threadpool(analyses_repo.lire, analysis_id, utilisateur["id"])
        if not analyse:
            raise HTTPException(status_code=404, detail="Analyse introuvable.")
        if (analyse["label"] != resultat["label"]
                or abs(analyse["confidence"] - resultat["confidence"]) > 0.01):
            raise HTTPException(status_code=422, detail="L'image ne correspond pas à cette analyse.")
        statut = analyse["status"]
        decision = analyse["reviewed_at"]
        relecture = {
            "analysis_id": str(analysis_id),
            "created_at": datetime.fromisoformat(analyse["created_at"]),
            "statut": statut,
            "verdict_corrige": analyse["corrected_label"],
            "date_decision": datetime.fromisoformat(decision) if decision else None,
        }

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

    # Le compte rendu IA suit le verdict du modèle : signalé s'il a été corrigé.
    if statut == "corrected" and texte and texte != gemini_report.TEXTE_SECOURS:
        texte = f"{NOTE_CORRECTION}\n\n{texte}"

    pdf, analysis_id = build_report(
        image,
        resultat["label"],
        resultat["confidence"],
        carte=carte,
        carte_indisponible=carte is None,
        texte_medecin=texte,
        **relecture,
    )
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="rapport_{analysis_id}.pdf"'},
    )