"""Tests US9 (T9.5) : la carte de chaleur dans le rapport PDF.

Les images sont générées par les tests : aucune radiographie dans le dépôt.
Le modèle est simulé par défaut. Pour tester avec le vrai modèle :
définir RUN_REAL_MODEL=1 puis  python -m pytest test_report_carte.py -v
"""

import io
import os

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader

import model_service
from main import app
from report_pdf import build_report

client = TestClient(app)


def _image(taille=64):
    rng = np.random.default_rng(0)
    pixels = rng.integers(40, 200, (taille, taille), dtype=np.uint8)
    return Image.fromarray(pixels).convert("RGB")


def _png(image):
    tampon = io.BytesIO()
    image.save(tampon, format="PNG")
    return tampon.getvalue()


def _texte(pdf: bytes) -> str:
    brut = "".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages)
    return " ".join(brut.split())  # les retours à la ligne du PDF ne comptent pas


@pytest.fixture
def modele_simule(monkeypatch):
    """Analyse et carte simulées : ces tests ne chargent pas le vrai modèle."""
    monkeypatch.setattr(model_service, "analyser",
                        lambda data: {"label": "pneumonia", "confidence": 0.94})
    monkeypatch.setattr(model_service, "expliquer", lambda data: _png(_image(224)))


def test_rapport_avec_carte_montre_original_et_carte():
    pdf, _ = build_report(_image(), "pneumonia", 0.97, carte=_image(224))
    texte = _texte(pdf)
    assert "Radiographie" in texte
    assert "Carte de chaleur" in texte
    assert "la région la plus influente" in texte
    assert "pas une localisation certaine de lésion" in texte
    assert texte.count("Avertissement") == 1


def test_rapport_avec_carte_tient_sur_une_page():
    pdf, _ = build_report(_image(), "normal", 0.99, carte=_image(224))
    assert len(PdfReader(io.BytesIO(pdf)).pages) == 1


def test_rapport_sans_carte_reste_valide():
    pdf, _ = build_report(_image(), "normal", 0.99)
    texte = _texte(pdf)
    assert "Résultat" in texte
    assert "Carte de chaleur" not in texte


def test_rapport_signale_une_carte_indisponible():
    pdf, _ = build_report(_image(), "normal", 0.99, carte_indisponible=True)
    assert "non disponible" in _texte(pdf)


def test_report_endpoint_contient_la_carte_de_chaleur(modele_simule):
    r = client.post("/report", files={"file": ("radio.png", _png(_image()), "image/png")})
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    texte = _texte(r.content)
    assert "Carte de chaleur" in texte
    assert "Radiographie" in texte


def test_report_n_expose_pas_le_nom_du_fichier_envoye(modele_simule):
    r = client.post("/report", files={"file": ("nom_secret_patient.png", _png(_image()), "image/png")})
    assert r.status_code == 200
    assert "nom_secret_patient" not in _texte(r.content)
    assert "nom_secret_patient" not in r.headers["content-disposition"]


@pytest.mark.skipif(not os.getenv("RUN_REAL_MODEL"),
                    reason="Charge le modèle de 2 Go : définir RUN_REAL_MODEL=1 pour l'activer")
def test_report_vrai_modele_contient_la_carte_de_chaleur():
    r = client.post("/report", files={"file": ("radio.png", _png(_image()), "image/png")})
    assert r.status_code == 200
    assert "Carte de chaleur" in _texte(r.content)