"""Tests HTTP de GET /stats (US19, T19.3).

L'identification est remplacée par un utilisateur de test (surcharge de get_current_user).

Lancement depuis le dossier api/ :
    pytest -v test_stats_api.py
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from current_user import get_current_user
from db import connexion
from routers import stats

app = FastAPI()
app.include_router(stats.router)
client = TestClient(app)


@pytest.fixture(autouse=True)
def nettoyer_surcharges():
    yield
    app.dependency_overrides.clear()


def connecte_comme(user_id):
    app.dependency_overrides[get_current_user] = lambda: {"id": user_id, "email": "test@example.com"}


def ajouter_analyse(user_id, label="pneumonia", status="pending"):
    with connexion() as conn:
        conn.execute(
            "INSERT INTO analyses (user_id, created_at, label, confidence, status, reviewed_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, "2026-12-14T09:30:00+00:00", label, 0.9, status,
             None if status == "pending" else "2026-12-15T10:00:00+00:00"),
        )


def test_sans_connexion_l_acces_est_refuse():
    assert client.get("/stats").status_code == 401


def test_un_nouvel_utilisateur_a_des_statistiques_vides(creer_utilisateur):
    connecte_comme(creer_utilisateur())
    reponse = client.get("/stats")
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["total"] == 0
    assert corps["part_validee"] == 0.0
    assert corps["par_semaine"] == []


def test_les_statistiques_reprennent_les_analyses_de_l_utilisateur(creer_utilisateur):
    user = creer_utilisateur()
    ajouter_analyse(user, "pneumonia", "validated")
    ajouter_analyse(user, "normal", "pending")
    connecte_comme(user)
    corps = client.get("/stats").json()
    assert corps["total"] == 2
    assert corps["pneumonies"] == 1
    assert corps["validees"] == 1
    assert corps["part_validee"] == pytest.approx(0.5)
    assert corps["par_semaine"] == [{"debut": "2026-12-14", "nombre": 2}]


def test_un_utilisateur_ne_voit_pas_l_activite_d_un_autre(creer_utilisateur):
    a = creer_utilisateur("a@example.com")
    b = creer_utilisateur("b@example.com")
    ajouter_analyse(a)
    ajouter_analyse(a)
    connecte_comme(b)
    assert client.get("/stats").json()["total"] == 0
    connecte_comme(a)
    assert client.get("/stats").json()["total"] == 2