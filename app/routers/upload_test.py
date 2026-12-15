"""Route temporaire de test pour la validation de fichiers (US8).

TODO: à supprimer quand US6 sera prête (la validation sera appelée depuis /predict).
"""

from fastapi import APIRouter, File, UploadFile

from app.services.file_validator import validate_file

router = APIRouter()


@router.post("/upload-test")
async def upload_test(file: UploadFile = File(...)) -> dict[str, object]:
    """Valide un fichier uploadé et retourne un statut simple.

    Cette route sert uniquement à vérifier les codes HTTP 400/413 en attendant
    l'intégration dans /predict (US6).
    """
    content = await validate_file(file)
    return {"status": "ok", "size": len(content)}
