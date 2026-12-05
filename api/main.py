"""PulmoVision - squelette de l'API (Sprint 1, tâche S2).

Le endpoint /predict est FACTICE : il renvoie toujours la même réponse.
Il sert uniquement à permettre au frontend de se connecter avant l'US6.
La vraie validation des fichiers (US8) et le vrai modèle (US6) viendront au Sprint 2.

Lancement :
    pip install fastapi "uvicorn[standard]" python-multipart
    uvicorn main:app --reload --port 8000
Documentation Swagger : http://localhost:8000/docs
"""

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="PulmoVision API",
    description="API de détection de pneumonie sur radiographies thoraciques (version factice).",
    version="0.1.0",
)

# Origines autorisées pour le frontend en local (React/Vite ou Create React App).
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

ALLOWED_TYPES = {"image/png", "image/jpeg"}


@app.get("/health")
def health():
    """Vérifie que l'API répond."""
    return {"status": "ok"}


@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    """Contrat de réponse (identique à celui de la vraie API) :
    {"label": "pneumonia" | "normal", "confidence": 0.94}
    """
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Format non supporté : utilisez une image PNG, JPG ou JPEG.",
        )
    # Réponse fixe : aucune analyse n'est réalisée à ce stade.
    return {"label": "pneumonia", "confidence": 0.94}
