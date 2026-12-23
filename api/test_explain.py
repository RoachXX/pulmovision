"""Tests US9 (T9.6) : POST /explain et carte de chaleur.

Les images sont générées par le test : aucune radiographie dans le dépôt.
Le modèle (environ 2 Go) est simulé par défaut. Pour tester avec le vrai modèle :
définir RUN_REAL_MODEL=1 puis  python -m pytest test_explain.py -v
"""

import io
import os

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

import model_service
from main import app

client = TestClient(app)

modele_reel = pytest.mark.skipif(
    not os.getenv("RUN_REAL_MODEL"),
    reason="Charge le modèle de 2 Go : définir RUN_REAL_MODEL=1 pour l'activer",
)


def _image_png(taille=64):
    """Image PNG synthétique (dégradé + bruit), valide pour la validation et le modèle."""
    rng = np.random.default_rng(0)
    base = np.linspace(0, 255, taille, dtype=np.float32)[None, :].repeat(taille, axis=0)
    pixels = np.clip(base + rng.normal(0, 20, (taille, taille)), 0, 255).astype("uint8")
    buffer = io.BytesIO()
    Image.fromarray(pixels).convert("RGB").save(buffer, format="PNG")
    return buffer.getvalue()


def _png_carte():
    buffer = io.BytesIO()
    Image.new("RGB", (224, 224), (200, 40, 40)).save(buffer, format="PNG")
    return buffer.getvalue()


def _post(nom="radio.png", contenu=None, type_mime="image/png", c=client):
    contenu = _image_png() if contenu is None else contenu
    return c.post("/explain", files={"file": (nom, contenu, type_mime)})


@pytest.fixture
def expliquer_simule(monkeypatch):
    monkeypatch.setattr(model_service, "expliquer", lambda data: _png_carte())


# ---------- sans le vrai modèle ----------

def test_explain_renvoie_une_image_png_224(expliquer_simule):
    r = _post()
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"
    assert r.headers["cache-control"] == "no-store"
    image = Image.open(io.BytesIO(r.content))
    assert image.format == "PNG"
    assert image.size == (224, 224)


def test_explain_refuse_un_faux_png():
    r = _post(contenu=b"\x89PNG\r\n\x1a\n pas une image")
    assert r.status_code == 400


def test_explain_refuse_un_pdf():
    r = _post(nom="document.pdf", contenu=b"%PDF-1.4 test", type_mime="application/pdf")
    assert r.status_code in (400, 415)


def test_explain_exige_un_fichier():
    assert client.post("/explain").status_code == 422


def test_explain_image_illisible_renvoie_400(monkeypatch):
    def refuse(data):
        raise ValueError("détail interne")

    monkeypatch.setattr(model_service, "expliquer", refuse)
    r = _post()
    assert r.status_code == 400
    assert "détail interne" not in r.text


def test_explain_modele_indisponible_renvoie_503(monkeypatch):
    def indisponible(data):
        raise model_service.ModeleIndisponible("chemin secret")

    monkeypatch.setattr(model_service, "expliquer", indisponible)
    r = _post()
    assert r.status_code == 503
    assert "secret" not in r.text


def test_explain_erreur_interne_sans_details(monkeypatch):
    def boom(data):
        raise RuntimeError("secret interne")

    monkeypatch.setattr(model_service, "expliquer", boom)
    c = TestClient(app, raise_server_exceptions=False)
    r = _post(c=c)
    assert r.status_code == 500
    assert "secret interne" not in r.text
    assert "Traceback" not in r.text


# ---------- avec le vrai modèle (désactivés par défaut) ----------

@modele_reel
def test_explain_vrai_modele_renvoie_une_carte_224():
    r = _post()
    assert r.status_code == 200
    assert Image.open(io.BytesIO(r.content)).size == (224, 224)


@modele_reel
@pytest.mark.parametrize("classe", [0, 1])
def test_carte_forme_et_valeurs_pour_les_deux_classes(classe):
    model_service.charger()
    import inference

    carte = inference.gradcam_vit(_image_png(), classe=classe)
    assert carte.shape == (14, 14)
    assert float(carte.min()) >= 0.0
    assert float(carte.max()) <= 1.0
    assert np.isfinite(carte).all()


@modele_reel
def test_les_cartes_des_deux_classes_different():
    model_service.charger()
    import inference

    image = _image_png()
    assert not np.allclose(
        inference.gradcam_vit(image, classe=0), inference.gradcam_vit(image, classe=1)
    )


@modele_reel
def test_explain_ne_modifie_pas_la_prediction():
    model_service.charger()
    avant = model_service.analyser(_image_png())
    _post()
    apres = model_service.analyser(_image_png())
    assert avant == apres