"""Tests HTTP de PATCH /analyses/{id}/review (US18, T18.4).

La dépendance « get_current_user » (current_user.py) est remplacée par un utilisateur de
test. Quand l'authentification d'Imane (T11.2) sera fusionnée, on pourra utiliser un vrai
jeton (voir api/conftest.py).

Lancement depuis le dossier api/ :
    pytest -v test_review_api.py
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from current_user import get_current_user
from db import connexion, maintenant
from routers import review

app = FastAPI()
app.include_router(review.router)
client = TestClient(app)


@pytest.fixture(autouse=True)
def nettoyer_surcharges():
    yield
    app.dependency_overrides.clear()


def connecte_comme(user_id):
    app.dependency_overrides[get_current_user] = lambda: {"id": user_id, "email": "test@example.com"}


def creer_analyse(user_id, label="pneumonia", confidence=0.9):
    with connexion() as conn:
        return conn.execute(
            "INSERT INTO analyses (user_id, created_at, label, confidence) VALUES (?, ?, ?, ?)",
            (user_id, maintenant(), label, confidence),
        ).lastrowid


def test_sans_connexion_l_acces_est_refuse(creer_utilisateur):
    analyse = creer_analyse(creer_utilisateur())
    reponse = client.patch(f"/analyses/{analyse}/review", json={"decision": "validate"})
    assert reponse.status_code == 401


def test_valider_renvoie_l_analyse_validee(creer_utilisateur):
    user = creer_utilisateur()
    analyse = creer_analyse(user)
    connecte_comme(user)
    reponse = client.patch(f"/analyses/{analyse}/review", json={"decision": "validate"})
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["status"] == "validated"
    assert corps["label"] == "pneumonia"
    assert corps["corrected_label"] is None
    assert corps["reviewed_at"] is not None
    assert "user_id" not in corps


def test_corriger_conserve_le_verdict_d_origine(creer_utilisateur):
    user = creer_utilisateur()
    analyse = creer_analyse(user, label="pneumonia")
    connecte_comme(user)
    reponse = client.patch(
        f"/analyses/{analyse}/review",
        json={"decision": "correct", "corrected_label": "normal"},
    )
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["status"] == "corrected"
    assert corps["corrected_label"] == "normal"
    assert corps["label"] == "pneumonia"


def test_l_analyse_d_un_autre_utilisateur_est_introuvable(creer_utilisateur):
    proprietaire = creer_utilisateur("a@example.com")
    intrus = creer_utilisateur("b@example.com")
    analyse = creer_analyse(proprietaire)
    connecte_comme(intrus)
    reponse = client.patch(f"/analyses/{analyse}/review", json={"decision": "validate"})
    assert reponse.status_code == 404
    with connexion() as conn:
        statut = conn.execute("SELECT status FROM analyses WHERE id = ?", (analyse,)).fetchone()["status"]
    assert statut == "pending"


def test_une_analyse_inexistante_renvoie_404(creer_utilisateur):
    connecte_comme(creer_utilisateur())
    reponse = client.patch("/analyses/999/review", json={"decision": "validate"})
    assert reponse.status_code == 404


@pytest.mark.parametrize(
    "corps",
    [
        {"decision": "correct"},
        {"decision": "correct", "corrected_label": "cancer"},
        {"decision": "correct", "corrected_label": "pneumonia"},
        {"decision": "validate", "corrected_label": "normal"},
        {"decision": "supprimer"},
        {},
    ],
)
def test_une_decision_invalide_renvoie_422(creer_utilisateur, corps):
    user = creer_utilisateur()
    analyse = creer_analyse(user, label="pneumonia")
    connecte_comme(user)
    reponse = client.patch(f"/analyses/{analyse}/review", json=corps)
    assert reponse.status_code == 422
    with connexion() as conn:
        statut = conn.execute("SELECT status FROM analyses WHERE id = ?", (analyse,)).fetchone()["status"]
    assert statut == "pending"