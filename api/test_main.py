"""Tests de l'API (S2, mis à jour pour l'US6 : inférence réelle).

Lancement depuis le dossier api/ :
    pip install -r requirements.txt
    pytest -v
"""

import io

from fastapi.testclient import TestClient
from PIL import Image

import model_service
from main import app

client = TestClient(app)


def _png_bytes() -> bytes:
    """Crée en mémoire une petite image PNG : aucun fichier, aucune radio."""
    buffer = io.BytesIO()
    Image.new("RGB", (256, 256), color=(128, 128, 128)).save(buffer, format="PNG")
    return buffer.getvalue()


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_predict_returns_real_prediction():
    # Une vraie image passe par le prétraitement et le vrai modèle.
    response = client.post("/predict", files={"file": ("image.png", _png_bytes(), "image/png")})
    assert response.status_code == 200
    body = response.json()
    assert body["label"] in {"normal", "pneumonia"}
    assert 0.0 <= body["confidence"] <= 1.0


def test_predict_rejects_fake_png():
    # En-tête PNG seul : ce n'est pas une vraie image, elle doit être refusée.
    fake_png = b"\x89PNG\r\n\x1a\n"
    response = client.post("/predict", files={"file": ("radio.png", fake_png, "image/png")})
    assert response.status_code == 400


def test_predict_rejects_pdf():
    response = client.post("/predict", files={"file": ("doc.pdf", b"%PDF-1.4", "application/pdf")})
    assert response.status_code == 400


def test_predict_requires_a_file():
    response = client.post("/predict")
    assert response.status_code == 422


def test_predict_modele_indisponible(monkeypatch):
    def en_panne(data):
        raise model_service.ModeleIndisponible("x")

    monkeypatch.setattr(model_service, "analyser", en_panne)
    response = client.post("/predict", files={"file": ("image.png", _png_bytes(), "image/png")})
    assert response.status_code == 503
    assert "indisponible" in response.json()["detail"]


def test_predict_erreur_interne_sans_details(monkeypatch):
    def plante(data):
        raise RuntimeError("secret C:\\chemin\\interne")

    monkeypatch.setattr(model_service, "analyser", plante)
    response = client.post("/predict", files={"file": ("image.png", _png_bytes(), "image/png")})
    assert response.status_code == 500
    assert "secret" not in response.text
    assert "C:" not in response.text