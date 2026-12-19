"""Tests US9 (T9.6) : POST /explain et carte de chaleur.

Les images sont générées par le test : aucune radiographie dans le dépôt.
"""

import io

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

import model_service
from main import app

client = TestClient(app)


def _image_png(taille=64):
    """Image PNG synthétique (dégradé + bruit), valide pour la validation et le modèle."""
    rng = np.random.default_rng(0)
    base = np.linspace(0, 255, taille, dtype=np.float32)[None, :].repeat(taille, axis=0)
    pixels = np.clip(base + rng.normal(0, 20, (taille, taille)), 0, 255).astype("uint8")
    buffer = io.BytesIO()
    Image.fromarray(pixels).convert("RGB").save(buffer, format="PNG")
    return buffer.getvalue()


def _post(nom="radio.png", contenu=None, type_mime="image/png"):
    contenu = _image_png() if contenu is None else contenu
    return client.post("/explain", files={"file": (nom, contenu, type_mime)})


def test_explain_renvoie_une_image_png_224():
    r = _post()
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"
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


@pytest.mark.parametrize("classe", [0, 1])
def test_carte_forme_et_valeurs_pour_les_deux_classes(classe):
    model_service.charger()
    import inference

    carte = inference.gradcam_vit(_image_png(), classe=classe)
    assert carte.shape == (14, 14)
    assert float(carte.min()) >= 0.0
    assert float(carte.max()) <= 1.0
    assert np.isfinite(carte).all()


def test_les_cartes_des_deux_classes_different():
    model_service.charger()
    import inference

    image = _image_png()
    assert not np.allclose(
        inference.gradcam_vit(image, classe=0), inference.gradcam_vit(image, classe=1)
    )


def test_explain_ne_modifie_pas_la_prediction():
    model_service.charger()
    avant = model_service.analyser(_image_png())
    _post()
    apres = model_service.analyser(_image_png())
    assert avant == apres