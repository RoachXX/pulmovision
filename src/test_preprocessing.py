from io import BytesIO

import numpy as np
import pytest
import torch
from PIL import Image

import preprocessing as pp


def make_bytes(mode="RGB", fmt="PNG", size=(500, 400), color=128):
    buffer = BytesIO()
    Image.new(mode, size, color).save(buffer, format=fmt)
    return buffer.getvalue()


@pytest.mark.parametrize("mode,fmt", [
    ("RGB", "PNG"), ("RGB", "JPEG"), ("L", "PNG"), ("L", "JPEG"), ("RGBA", "PNG"),
])
def test_sortie_valide(mode, fmt):
    x = pp.preprocess_image(make_bytes(mode, fmt))
    assert x.shape == (1, 3, 224, 224)
    assert x.dtype == torch.float32
    assert -1.0 <= x.min() and x.max() <= 1.0


def test_niveaux_de_gris_donne_3_canaux_identiques():
    x = pp.preprocess_image(make_bytes("L"))
    assert torch.equal(x[0, 0], x[0, 1]) and torch.equal(x[0, 1], x[0, 2])


@pytest.mark.parametrize("value,expected", [(0, -1.0), (255, 1.0)])
def test_normalisation(value, expected):
    x = pp.preprocess_image(make_bytes("L", color=value))
    assert torch.allclose(x, torch.full_like(x, expected))


def test_png_16_bits_non_sature():
    buffer = BytesIO()
    Image.fromarray(np.full((300, 300), 32768, dtype=np.uint16)).save(buffer, "PNG")
    x = pp.preprocess_image(buffer.getvalue())
    assert abs(x.mean().item()) < 0.02  # gris moyen, pas blanc


def test_accepte_chemin_et_flux(tmp_path):
    path = tmp_path / "radio.png"
    path.write_bytes(make_bytes())
    assert torch.equal(pp.preprocess_image(path),
                       pp.preprocess_image(BytesIO(path.read_bytes())))


@pytest.mark.parametrize("data,message", [
    (b"", "vide"),
    (b"ceci n'est pas une image", "corrompu"),
    (make_bytes()[:100], "corrompu"),
    (make_bytes(fmt="GIF"), "Format"),
    (b"0" * (pp.MAX_BYTES + 1), "taille"),
])
def test_fichiers_refuses(data, message):
    with pytest.raises(pp.PreprocessingError, match=message):
        pp.preprocess_image(data)


def test_dimensions_excessives(monkeypatch):
    monkeypatch.setattr(pp, "MAX_PIXELS", 1000)
    with pytest.raises(pp.PreprocessingError, match="dimensions"):
        pp.preprocess_image(make_bytes())


def test_fichier_introuvable(tmp_path):
    with pytest.raises(pp.PreprocessingError, match="lire"):
        pp.preprocess_image(tmp_path / "absent.png")


def test_identique_au_processeur_officiel():
    transformers = pytest.importorskip("transformers")
    processor = transformers.ViTImageProcessor(
        size={"height": 224, "width": 224}, resample=2,
        image_mean=[0.5] * 3, image_std=[0.5] * 3,
    )
    pixels = np.random.default_rng(0).integers(0, 256, (400, 500, 3), dtype=np.uint8)
    buffer = BytesIO()
    Image.fromarray(pixels).save(buffer, "PNG")
    expected = processor(Image.fromarray(pixels), return_tensors="pt")["pixel_values"]
    assert torch.allclose(pp.preprocess_image(buffer.getvalue()), expected, atol=0.02)


@pytest.mark.parametrize("mode", ["RGB", "L", "RGBA", "P", "CMYK"])
def test_accepte_pil_image(mode):
    image = Image.new(mode, (300, 200), 128)
    x = pp.preprocess_image(image)
    assert x.shape == (1, 3, 224, 224)
    assert image.mode == mode and image.size == (300, 200)  # entrée non modifiée


def test_pil_image_identique_aux_bytes():
    data = make_bytes("RGB", "PNG")
    assert torch.equal(pp.preprocess_image(Image.open(BytesIO(data))),
                       pp.preprocess_image(data))


def test_pil_image_16_bits_non_sature():
    image = Image.fromarray(np.full((300, 300), 32768, dtype=np.uint16))
    assert abs(pp.preprocess_image(image).mean().item()) < 0.02


def test_pil_image_dimensions_excessives(monkeypatch):
    monkeypatch.setattr(pp, "MAX_PIXELS", 1000)
    with pytest.raises(pp.PreprocessingError, match="dimensions"):
        pp.preprocess_image(Image.new("RGB", (500, 400)))
