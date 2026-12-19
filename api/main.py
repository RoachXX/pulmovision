"""PulmoVision - API FastAPI (Sprint 2, tâche S4 : structure par fonctionnalité).

main.py ne fait qu'assembler l'application. Chaque fonctionnalité a son routeur
dans le dossier routers/, ce qui évite que plusieurs personnes modifient le même fichier :

    routers/health.py   commun
    routers/predict.py  US6  (analyse de bout en bout)
    routers/report.py   US17 (rapport PDF)
    routers/review.py   US18 (valider ou corriger le verdict)

Lancement (depuis le dossier api/) :
    uvicorn main:app --reload --port 8000
Documentation Swagger : http://localhost:8000/docs
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import model_service
from routers import analyses, health, predict, report, review
from security import RateLimitMiddleware, SecurityHeadersMiddleware
from routers import health, predict, report, explain
from routers import stats
logger = logging.getLogger("pulmovision")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        model_service.charger()  # le modèle est chargé une seule fois, au démarrage
    except model_service.ModeleIndisponible:
        # L'API démarre quand même : /predict répondra 503 au lieu de planter.
        logger.exception("Le modèle n'a pas pu être chargé au démarrage")
    yield


app = FastAPI(
    title="PulmoVision API",
    description="API de détection de pneumonie sur radiographies thoraciques.",
    version="0.2.0",
    lifespan=lifespan,
)

# Origines autorisées pour un frontend navigateur en local. Avec Streamlit (qui appelle
# l'API depuis son serveur), ce réglage est sans effet : il sera retiré avec l'US12.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(predict.router)
app.include_router(report.router)
app.include_router(review.router)
app.include_router(explain.router)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.include_router(analyses.router)
app.include_router(stats.router)