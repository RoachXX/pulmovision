"""Tests de l'API factice (S2).

Lancement depuis le dossier api/ :
    pip install pytest httpx
    pytest -v
"""

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_predict_accepts_png():
    # En-tête PNG minimal : l'API factice ne lit pas le contenu de l'image.
    fake_png = b"\x89PNG\r\n\x1a\n"
    response = client.post("/predict", files={"file": ("radio.png", fake_png, "image/png")})
    assert response.status_code == 200
    body = response.json()
    assert body["label"] in {"normal", "pneumonia"}
    assert 0.0 <= body["confidence"] <= 1.0


def test_predict_rejects_pdf():
    response = client.post("/predict", files={"file": ("doc.pdf", b"%PDF-1.4", "application/pdf")})
    assert response.status_code == 400


def test_predict_requires_a_file():
    response = client.post("/predict")
    assert response.status_code == 422
