"""Routeur commun : vérification que l'API répond."""

from fastapi import APIRouter

router = APIRouter(tags=["santé"])


@router.get("/health")
def health():
    """Vérifie que l'API répond."""
    return {"status": "ok"}
