"""Tests du compte rendu Gemini : appel simulé, aucune clé ni réseau nécessaires."""
import json
from datetime import datetime
from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader

import gemini_report
import model_service
from main import app
from report_pdf import build_report


class FausseReponse:
    def __init__(self, texte="Compte rendu formel de test."):
        self._texte = texte

    def raise_for_status(self):
        pass

    def json(self):
        return {"candidates": [{"content": {"parts": [{"text": self._texte}]}}]}


def _texte_pdf(pdf: bytes) -> str:
    texte = " ".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages)
    return " ".join(texte.split())  # les retours à la ligne deviennent des espaces


def _image():
    return Image.new("RGB", (64, 64), (128, 128, 128))


def test_sans_cle_pas_de_compte_rendu(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert gemini_report.generer_compte_rendu("normal", 0.9) is None


def test_renvoie_le_texte_de_gemini(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "cle-de-test")
    monkeypatch.setattr(gemini_report.httpx, "post", lambda *a, **k: FausseReponse())
    assert gemini_report.generer_compte_rendu("pneumonia", 0.9) == "Compte rendu formel de test."


def test_l_image_part_reencodee_sans_nom_de_fichier_ni_cle(monkeypatch):
    envoye = {}

    def faux_post(url, **kwargs):
        envoye.update(kwargs)
        return FausseReponse()

    monkeypatch.setenv("GEMINI_API_KEY", "cle-de-test")
    monkeypatch.setattr(gemini_report.httpx, "post", faux_post)
    gemini_report.generer_compte_rendu("pneumonia", 0.87, "validated", _image())
    parties = envoye["json"]["contents"][0]["parts"]
    assert parties[1]["inline_data"]["mime_type"] == "image/jpeg"
    corps = json.dumps(parties[0]).lower()
    assert "87 %" in corps and "pneumonie" in corps
    assert ".png" not in corps and ".jpg" not in corps
    assert "cle-de-test" not in json.dumps(envoye["json"])
    assert envoye["headers"] == {"x-goog-api-key": "cle-de-test"}


def test_echec_de_gemini_donne_le_texte_de_secours(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("panne")

    monkeypatch.setenv("GEMINI_API_KEY", "cle-de-test")
    monkeypatch.setattr(gemini_report.httpx, "post", boom)
    assert gemini_report.generer_compte_rendu("normal", 0.5) == gemini_report.TEXTE_SECOURS


def test_la_cle_fournie_est_utilisee_sans_variable_d_environnement(monkeypatch):
    envoye = {}

    def faux_post(url, **kwargs):
        envoye.update(kwargs)
        return FausseReponse()

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(gemini_report.httpx, "post", faux_post)
    texte = gemini_report.generer_compte_rendu("normal", 0.5, cle="cle-saisie")
    assert texte == "Compte rendu formel de test."
    assert envoye["headers"] == {"x-goog-api-key": "cle-saisie"}


def test_pdf_avec_compte_rendu_signature_et_mention_ia():
    pdf, _ = build_report(_image(), "pneumonia", 0.9, analysis_id="ABC123",
                          created_at=datetime(2026, 12, 18, 9, 30),
                          texte_medecin="Texte <b>de</b> test & plus.")
    texte = _texte_pdf(pdf)
    assert len(PdfReader(BytesIO(pdf)).pages) == 2
    assert "Compte rendu" in texte
    assert "Texte généré par IA" in texte
    assert "Signature et cachet" in texte
    assert "Nom et prénom du médecin" in texte


def test_pdf_sans_compte_rendu_reste_sur_une_page():
    pdf, _ = build_report(_image(), "normal", 0.2)
    assert len(PdfReader(BytesIO(pdf)).pages) == 1


def test_un_seul_avertissement_a_la_fin_du_rapport():
    pdf, _ = build_report(_image(), "pneumonia", 0.9, carte=_image(),
                          texte_medecin="Compte rendu de test.")
    texte = _texte_pdf(pdf)
    assert texte.count("Avertissement") == 1
    assert "Prototype académique" in texte
    assert "Texte généré par IA" in texte
    assert "ne constitue pas un diagnostic" in texte
    assert "224 × 224" not in texte
    assert texte.index("Signature et cachet") < texte.index("Avertissement")


def test_endpoint_report_contient_le_compte_rendu(monkeypatch):
    monkeypatch.setattr(model_service, "analyser",
                        lambda data: {"label": "pneumonia", "confidence": 0.94})

    def pas_de_carte(data):
        raise RuntimeError("carte simulée indisponible")

    monkeypatch.setattr(model_service, "expliquer", pas_de_carte)
    monkeypatch.setattr(gemini_report, "generer_compte_rendu",
                        lambda label, confidence, statut=None, image=None, cle=None: "Compte rendu simulé.")
    buf = BytesIO()
    Image.new("RGB", (200, 160), (120, 120, 120)).save(buf, "PNG")
    r = TestClient(app).post("/report", files={"file": ("radio.png", buf.getvalue(), "image/png")})
    assert r.status_code == 200
    texte = _texte_pdf(r.content)
    assert "Compte rendu simulé." in texte
    assert "Signature et cachet" in texte