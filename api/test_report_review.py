"""T18.4 (US18) : POST /report avec analysis_id reprend le statut de l'analyse."""
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader

import analyses_repo
import gemini_report
import model_service
from current_user import get_current_user
from main import app

client = TestClient(app)


def _png() -> bytes:
    tampon = BytesIO()
    Image.new("RGB", (224, 224), "gray").save(tampon, "PNG")
    return tampon.getvalue()


def _analyse(status="pending", corrected_label=None, reviewed_at=None, label="normal"):
    return {"id": 7, "created_at": "2026-12-22T10:00:00", "label": label, "confidence": 0.98,
            "status": status, "corrected_label": corrected_label, "reviewed_at": reviewed_at}


@pytest.fixture
def analyses(monkeypatch):
    """Analyses par (identifiant, utilisateur) ; modèle et Gemini remplacés."""
    enregistrees = {}
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: {"id": 1})
    monkeypatch.setattr(analyses_repo, "lire",
                        lambda analysis_id, user_id: enregistrees.get((analysis_id, user_id)))
    monkeypatch.setattr(model_service, "analyser",
                        lambda data: {"label": "normal", "confidence": 0.98})
    monkeypatch.setattr(model_service, "expliquer", lambda data: _png())
    monkeypatch.setattr(gemini_report, "generer_compte_rendu",
                        lambda *args: "Texte exemple du compte rendu.")
    return enregistrees


def _exporter():
    return client.post("/report", files={"file": ("radio.png", _png(), "image/png")},
                       data={"analysis_id": "7"})


def _texte(pdf: bytes) -> str:
    pages = PdfReader(BytesIO(pdf)).pages
    return " ".join(" ".join(page.extract_text() for page in pages).split())


def test_rapport_reprend_la_validation(analyses):
    analyses[(7, 1)] = _analyse("validated", reviewed_at="2026-12-22T11:00:00")
    reponse = _exporter()
    assert reponse.status_code == 200
    texte = _texte(reponse.content)
    assert "Validé par un relecteur" in texte
    assert "sans tenir compte de la correction" not in texte


def test_rapport_reprend_le_verdict_corrige(analyses):
    analyses[(7, 1)] = _analyse("corrected", "pneumonia", "2026-12-22T11:00:00")
    reponse = _exporter()
    assert reponse.status_code == 200
    texte = _texte(reponse.content)
    assert "Corrigé par un relecteur" in texte
    assert "Verdict final (relecteur) : Pneumonie" in texte
    assert "sans tenir compte de la correction" in texte


def test_rapport_refuse_l_analyse_d_un_autre_utilisateur(analyses):
    analyses[(7, 2)] = _analyse()
    assert _exporter().status_code == 404


def test_rapport_refuse_une_image_qui_ne_correspond_pas(analyses):
    analyses[(7, 1)] = _analyse(label="pneumonia")
    assert _exporter().status_code == 422