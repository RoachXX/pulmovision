"""L'original affiché (interface, PDF) doit être décodé comme celui que voit le modèle."""
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

import model_service  # ajoute src/ au chemin d'import

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "frontend"))
from preprocessing import load_image  # noqa: E402
from vue_image import vers_rgb  # noqa: E402


def _png_rgb():
    rng = np.random.default_rng(0)
    buf = BytesIO()
    Image.fromarray(rng.integers(0, 255, (30, 20, 3), dtype=np.uint8)).save(buf, "PNG")
    return buf.getvalue()


def _png_16_bits():
    pixels = np.linspace(0, 65535, 30 * 20, dtype=np.uint16).reshape(30, 20)
    buf = BytesIO()
    Image.fromarray(pixels).save(buf, "PNG")
    return buf.getvalue()


def _jpeg_exif_rotation():
    rng = np.random.default_rng(1)
    exif = Image.Exif()
    exif[0x0112] = 6  # à pivoter de 90°
    buf = BytesIO()
    Image.fromarray(rng.integers(0, 255, (10, 20, 3), dtype=np.uint8)).save(buf, "JPEG", exif=exif)
    return buf.getvalue()


@pytest.mark.parametrize("fabrique", [_png_rgb, _png_16_bits, _jpeg_exif_rotation])
def test_l_original_affiche_est_celui_du_modele(fabrique):
    data = fabrique()
    attendu = load_image(data)
    assert vers_rgb(data).size == attendu.size
    assert np.array_equal(np.asarray(vers_rgb(data)), np.asarray(attendu))
    assert np.array_equal(np.asarray(model_service.lire_image(data)), np.asarray(attendu))


def test_l_exif_est_pris_en_compte():
    assert vers_rgb(_jpeg_exif_rotation()).size == (10, 20)  # 20x10 pivotée