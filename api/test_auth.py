"""Tests de l'US11 : inscription, connexion, JWT, protection et limitation du login."""

import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
import pytest
from fastapi.testclient import TestClient

import current_user
from auth_tokens import ALGORITHME
from db import connexion
from main import app
from routers.auth import router as auth_router
from security import RateLimitMiddleware

client = TestClient(app)


@pytest.fixture
def sans_surcharge():
    """Désactive la surcharge de conftest pour tester la vraie authentification."""
    app.dependency_overrides.pop(current_user.get_current_user, None)
    app.dependency_overrides.pop(current_user.get_current_user_optional, None)
    yield
    app.dependency_overrides.pop(current_user.get_current_user, None)
    app.dependency_overrides.pop(current_user.get_current_user_optional, None)


def _inscrire(email="imane@example.com", password="motdepasse123"):
    return client.post("/auth/register", json={"email": email, "password": password})


def test_inscription_hache_le_mot_de_passe(sans_surcharge):
    reponse = _inscrire()
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["email"] == "imane@example.com"
    assert "password" not in corps

    with connexion() as conn:
        ligne = conn.execute(
            "SELECT password_hash FROM users WHERE email = ?", ("imane@example.com",)
        ).fetchone()
    assert ligne is not None
    assert ligne["password_hash"] != "motdepasse123"
    assert bcrypt.checkpw(b"motdepasse123", ligne["password_hash"].encode("ascii"))


def test_inscription_email_deja_utilise(sans_surcharge):
    assert _inscrire().status_code == 200
    reponse = _inscrire()
    assert reponse.status_code == 400
    assert "password" not in reponse.text.lower()


def test_connexion_correcte(sans_surcharge):
    assert _inscrire().status_code == 200
    reponse = client.post(
        "/auth/login", json={"email": "imane@example.com", "password": "motdepasse123"}
    )
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["token_type"] == "bearer"
    assert corps["expires_in"] == 3600
    assert "password" not in corps


def test_mauvais_mot_de_passe_et_email_inconnu_meme_message(sans_surcharge, monkeypatch):
    assert _inscrire().status_code == 200

    appels = {"n": 0}
    vrai_checkpw = bcrypt.checkpw

    def espion(password, hashed):
        appels["n"] += 1
        return vrai_checkpw(password, hashed)

    monkeypatch.setattr("routers.auth.bcrypt.checkpw", espion)

    mauvais = client.post(
        "/auth/login", json={"email": "imane@example.com", "password": "mauvais"}
    )
    inconnu = client.post(
        "/auth/login", json={"email": "inconnu@example.com", "password": "motdepasse123"}
    )
    assert mauvais.status_code == 401
    assert inconnu.status_code == 401
    assert mauvais.json() == inconnu.json()
    assert mauvais.json()["detail"] == inconnu.json()["detail"]
    # Le hash factice doit ?tre v?rifi? m?me quand l'e-mail est inconnu.
    assert appels["n"] == 2
    assert "motdepasse123" not in mauvais.text
    assert "mauvais" not in mauvais.text
    assert "inconnu@example.com" not in inconnu.text


def test_jeton_expire_401(sans_surcharge):
    assert _inscrire().status_code == 200
    jeton = jwt.encode(
        {
            "sub": "1",
            "email": "imane@example.com",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        os.environ["JWT_SECRET"],
        algorithm=ALGORITHME,
    )
    reponse = client.get("/analyses", headers={"Authorization": f"Bearer {jeton}"})
    assert reponse.status_code == 401


def test_jeton_falsifie_401(sans_surcharge):
    reponse = client.get(
        "/analyses", headers={"Authorization": "Bearer jeton.falsifie.xyz"}
    )
    assert reponse.status_code == 401


def test_jeton_sans_secret_echec_clair(sans_surcharge, monkeypatch):
    """Aucune valeur par défaut : sans JWT_SECRET, la vérification échoue clairement."""
    assert _inscrire().status_code == 200
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(RuntimeError, match="JWT_SECRET est obligatoire"):
        client.get("/analyses", headers={"Authorization": "Bearer jeton.falsifie.xyz"})
    with pytest.raises(RuntimeError, match="JWT_SECRET est obligatoire"):
        client.post(
            "/auth/login", json={"email": "imane@example.com", "password": "motdepasse123"}
        )


def test_absence_de_jeton_401_sur_predict_report_et_explain(sans_surcharge):
    for chemin in ("/predict", "/report", "/explain"):
        reponse = client.post(
            chemin,
            files={"file": ("radio.png", b"contenu", "image/png")},
        )
        assert reponse.status_code == 401


def test_health_reste_public(sans_surcharge):
    assert client.get("/health").status_code == 200


def test_mot_de_passe_jamais_dans_les_reponses(sans_surcharge):
    reponse = _inscrire()
    assert "motdepasse123" not in reponse.text
    connexion = client.post(
        "/auth/login", json={"email": "imane@example.com", "password": "motdepasse123"}
    )
    assert "motdepasse123" not in connexion.text


def test_limitation_du_login_429(sans_surcharge):
    assert _inscrire().status_code == 200
    # Application minimale pour fixer la limite sans modifier l'app déjà démarrée.
    from fastapi import FastAPI

    app_limitee = FastAPI()
    app_limitee.include_router(auth_router)
    app_limitee.add_middleware(RateLimitMiddleware, max_requests=2, window_seconds=60, auth_max_requests=2)
    client_limitee = TestClient(app_limitee)

    for _ in range(2):
        assert client_limitee.post(
            "/auth/login", json={"email": "imane@example.com", "password": "motdepasse123"}
        ).status_code == 200
    reponse = client_limitee.post(
        "/auth/login", json={"email": "imane@example.com", "password": "motdepasse123"}
    )
    assert reponse.status_code == 429


def test_nom_et_prenom_enregistres_puis_modifies(sans_surcharge):
    corps = {"email": "nom@example.com", "password": "motdepasse123", "prenom": "Imane", "nom": "Test"}
    assert client.post("/auth/register", json=corps).status_code == 200
    login = client.post("/auth/login", json={"email": corps["email"], "password": corps["password"]}).json()
    assert (login["prenom"], login["nom"]) == ("Imane", "Test")
    entete = {"Authorization": f"Bearer {login['access_token']}"}
    reponse = client.put("/auth/profile", json={"prenom": "Sara", "nom": "Essai"}, headers=entete)
    assert reponse.json() == {"prenom": "Sara", "nom": "Essai"}
    assert client.put("/auth/profile", json={"prenom": "X", "nom": "Y"}).status_code == 401
