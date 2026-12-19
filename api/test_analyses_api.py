"""Tests de l'US13 : enregistrement dans /predict et historique (/analyses)."""

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import analyses_repo
import model_service
from current_user import get_current_user, get_current_user_optional
from main import app

client = TestClient(app)


def _png() -> bytes:
    tampon = io.BytesIO()
    Image.new("RGB", (64, 64), "white").save(tampon, format="PNG")
    return tampon.getvalue()


@pytest.fixture
def connecter():
    """Fait passer les requêtes pour celles d'un utilisateur donné, sans jeton réel."""
    anciens = dict(app.dependency_overrides)

    def _connecter(user_id, email="test@example.com"):
        utilisateur = {"id": user_id, "email": email}
        app.dependency_overrides[get_current_user] = lambda: utilisateur
        app.dependency_overrides[get_current_user_optional] = lambda: utilisateur

    yield _connecter
    app.dependency_overrides.clear()
    app.dependency_overrides.update(anciens)


def _analyse_simulee(monkeypatch, label="pneumonia", confidence=0.94):
    """Remplace le vrai modèle par une réponse fixe : le test ne charge jamais le modèle."""
    monkeypatch.setattr(
        model_service, "analyser", lambda data: {"label": label, "confidence": confidence}
    )


def test_historique_exige_une_connexion(monkeypatch):
    monkeypatch.setattr(app, "dependency_overrides", {})
    assert client.get("/analyses").status_code == 401
    assert client.get("/analyses/1").status_code == 401


def test_liste_vide_pour_un_nouvel_utilisateur(creer_utilisateur, connecter):
    connecter(creer_utilisateur())
    reponse = client.get("/analyses")
    assert reponse.status_code == 200
    assert reponse.json() == []


def test_la_liste_ne_contient_que_les_analyses_de_l_utilisateur(creer_utilisateur, connecter):
    alice = creer_utilisateur("alice@example.com")
    bob = creer_utilisateur("bob@example.com")
    analyses_repo.creer(alice, "pneumonia", 0.9)
    analyses_repo.creer(alice, "normal", 0.8)
    analyses_repo.creer(bob, "normal", 0.7)

    connecter(alice)
    reponse = client.get("/analyses")
    assert reponse.status_code == 200
    assert len(reponse.json()) == 2


def test_detail_d_une_analyse(creer_utilisateur, connecter):
    user_id = creer_utilisateur()
    analysis_id = analyses_repo.creer(user_id, "pneumonia", 0.94)
    connecter(user_id)

    reponse = client.get(f"/analyses/{analysis_id}")
    assert reponse.status_code == 200
    donnees = reponse.json()
    assert donnees["label"] == "pneumonia"
    assert donnees["confidence"] == 0.94
    assert donnees["status"] == "pending"
    assert "user_id" not in donnees


def test_analyse_d_un_autre_utilisateur_introuvable(creer_utilisateur, connecter):
    alice = creer_utilisateur("alice@example.com")
    bob = creer_utilisateur("bob@example.com")
    analysis_id = analyses_repo.creer(alice, "pneumonia", 0.9)

    connecter(bob)
    assert client.get(f"/analyses/{analysis_id}").status_code == 404
    assert client.get("/analyses/99999").status_code == 404


@pytest.mark.parametrize("limite", [0, 501, "abc"])
def test_limite_invalide(creer_utilisateur, connecter, limite):
    connecter(creer_utilisateur())
    assert client.get("/analyses", params={"limite": limite}).status_code == 422


def test_predict_enregistre_l_analyse_de_l_utilisateur_connecte(
    creer_utilisateur, connecter, monkeypatch
):
    _analyse_simulee(monkeypatch)
    user_id = creer_utilisateur()
    connecter(user_id)

    reponse = client.post("/predict", files={"file": ("image.png", _png(), "image/png")})

    assert reponse.status_code == 200
    donnees = reponse.json()
    assert donnees["label"] == "pneumonia"
    assert donnees["confidence"] == 0.94
    enregistree = analyses_repo.lire(donnees["analysis_id"], user_id)
    assert enregistree["label"] == "pneumonia"
    assert enregistree["status"] == "pending"


def test_predict_sans_utilisateur_est_refuse(creer_utilisateur, monkeypatch):
    # US11 : /predict est désormais protégé ; sans jeton, aucune analyse n'est créée.
    _analyse_simulee(monkeypatch)
    user_id = creer_utilisateur()
    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(get_current_user_optional, None)

    reponse = client.post("/predict", files={"file": ("image.png", _png(), "image/png")})

    assert reponse.status_code == 401
    assert analyses_repo.lister(user_id) == []