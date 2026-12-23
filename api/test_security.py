"""Tests de l'US12 (en-têtes de sécurité et limitation des requêtes).

Lancement depuis le dossier api/ :
    pytest -v test_security.py

Les tests utilisent une petite application de test : ils ne dépendent donc pas des
endpoints écrits par les autres propriétaires (US6, US17).
"""

import time

from fastapi import FastAPI
from fastapi.testclient import TestClient

from security import RateLimitMiddleware, SecurityHeadersMiddleware


def creer_app(max_requests=3, window_seconds=60, auth_max_requests=None):
    app = FastAPI()
    kwargs = dict(max_requests=max_requests, window_seconds=window_seconds)
    if auth_max_requests is not None:
        kwargs["auth_max_requests"] = auth_max_requests
    app.add_middleware(RateLimitMiddleware, **kwargs)
    app.add_middleware(SecurityHeadersMiddleware)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/predict")
    def predict():
        return {"ok": True}

    @app.post("/report")
    def report():
        return {"ok": True}

    @app.post("/auth/login")
    def login():
        return {"ok": True}

    @app.post("/auth/register")
    def register():
        return {"ok": True}

    @app.post("/explain")
    def explain():
        return {"ok": True}

    return app


def test_en_tetes_de_securite_presents():
    client = TestClient(creer_app())
    response = client.get("/health")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"


def test_depassement_de_la_limite_renvoie_429():
    client = TestClient(creer_app(max_requests=3))
    for _ in range(3):
        assert client.post("/predict").status_code == 200
    response = client.post("/predict")
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) >= 1
    assert "Trop de requêtes" in response.json()["detail"]


def test_les_reponses_429_ont_aussi_les_en_tetes_de_securite():
    client = TestClient(creer_app(max_requests=1))
    client.post("/predict")
    response = client.post("/predict")
    assert response.status_code == 429
    assert response.headers["x-content-type-options"] == "nosniff"


def test_predict_et_report_partagent_le_meme_compteur():
    client = TestClient(creer_app(max_requests=3))
    assert client.post("/predict").status_code == 200
    assert client.post("/predict").status_code == 200
    assert client.post("/report").status_code == 200
    assert client.post("/predict").status_code == 429


def test_health_n_est_pas_limite():
    client = TestClient(creer_app(max_requests=1))
    for _ in range(10):
        assert client.get("/health").status_code == 200


def test_la_limite_se_renouvelle_apres_la_fenetre():
    client = TestClient(creer_app(max_requests=1, window_seconds=1))
    assert client.post("/predict").status_code == 200
    assert client.post("/predict").status_code == 429
    time.sleep(1.2)
    assert client.post("/predict").status_code == 200


def test_application_reelle_a_les_en_tetes_de_securite():
    # Vérifie que les middlewares sont bien branchés dans main.py.
    from main import app

    response = TestClient(app).get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"


def test_auth_login_a_sa_propre_limite():
    client = TestClient(creer_app(max_requests=100, auth_max_requests=2))
    assert client.post("/auth/login").status_code == 200
    assert client.post("/auth/login").status_code == 200
    response = client.post("/auth/login")
    assert response.status_code == 429


def test_auth_register_a_sa_propre_limite():
    client = TestClient(creer_app(max_requests=100, auth_max_requests=2))
    assert client.post("/auth/register").status_code == 200
    assert client.post("/auth/register").status_code == 200
    assert client.post("/auth/register").status_code == 429


def test_blocage_auth_ne_bloque_pas_predict():
    client = TestClient(creer_app(max_requests=10, auth_max_requests=1))
    assert client.post("/auth/login").status_code == 200
    assert client.post("/auth/login").status_code == 429
    # /predict utilise un compteur s?par? : il doit rester accessible.
    assert client.post("/predict").status_code == 200


def test_blocage_predict_ne_bloque_pas_auth():
    client = TestClient(creer_app(max_requests=1, auth_max_requests=10))
    assert client.post("/predict").status_code == 200
    assert client.post("/predict").status_code == 429
    # /auth/* utilise un compteur s?par? : il doit rester accessible.
    assert client.post("/auth/login").status_code == 200


def test_depassement_de_la_limite_sur_report_renvoie_429():
    client = TestClient(creer_app(max_requests=2))
    assert client.post("/report").status_code == 200
    assert client.post("/report").status_code == 200
    response = client.post("/report")
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) >= 1


def test_explain_depassement_de_la_limite_renvoie_429():
    client = TestClient(creer_app(max_requests=3))
    for _ in range(3):
        assert client.post("/explain").status_code == 200
    response = client.post("/explain")
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) >= 1


def test_explain_partage_le_meme_compteur_que_predict_et_report():
    client = TestClient(creer_app(max_requests=3))
    assert client.post("/predict").status_code == 200
    assert client.post("/explain").status_code == 200
    assert client.post("/report").status_code == 200
    assert client.post("/explain").status_code == 429


def test_explain_est_dans_les_chemins_limites():
    # Garde-fou : si quelqu'un retire /explain de la liste, ce test échoue.
    from security import API_RATE_LIMITED_PATHS

    assert "/explain" in API_RATE_LIMITED_PATHS


def test_blocage_report_ne_bloque_pas_auth_login():
    client = TestClient(creer_app(max_requests=1, auth_max_requests=10))
    assert client.post("/report").status_code == 200
    assert client.post("/report").status_code == 429
    assert client.post("/auth/login").status_code == 200


def test_blocage_auth_login_ne_bloque_pas_report():
    client = TestClient(creer_app(max_requests=10, auth_max_requests=1))
    assert client.post("/auth/login").status_code == 200
    assert client.post("/auth/login").status_code == 429
    assert client.post("/report").status_code == 200


def test_blocage_auth_register_ne_bloque_pas_predict_ni_report():
    client = TestClient(creer_app(max_requests=10, auth_max_requests=1))
    assert client.post("/auth/register").status_code == 200
    assert client.post("/auth/register").status_code == 429
    assert client.post("/predict").status_code == 200
    assert client.post("/report").status_code == 200
