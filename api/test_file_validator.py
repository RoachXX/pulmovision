"""Tests de la validation des fichiers uploadés (US8).

Les tests appellent validate_file() directement, sans passer par /predict.
Les images valides sont générées en mémoire avec Pillow.
"""

from io import BytesIO

import pytest
from fastapi import HTTPException
from PIL import Image
from starlette.datastructures import UploadFile

from file_validator import validate_file


def _make_upload(
    content: bytes,
    filename: str = "image.png",
    content_type: str = "image/png",
) -> UploadFile:
    """Construit un UploadFile en mémoire pour les tests."""
    return UploadFile(file=BytesIO(content), filename=filename, headers={"content-type": content_type})


def _make_image_bytes(fmt: str = "PNG", size: tuple[int, int] = (224, 224)) -> bytes:
    """Génère une image valide en mémoire et retourne ses bytes."""
    buffer = BytesIO()
    image = Image.new("RGB", size, color=(255, 0, 0))
    image.save(buffer, format=fmt)
    return buffer.getvalue()


@pytest.mark.asyncio
async def test_reject_invalid_extension() -> None:
    """a) Extension invalide (.gif) -> 400 (CA1)."""
    file = _make_upload(b"fake", filename="image.gif", content_type="image/png")

    with pytest.raises(HTTPException) as exc:
        await validate_file(file)

    assert exc.value.status_code == 400
    assert exc.value.detail == "Extension de fichier non autorisée."


@pytest.mark.asyncio
async def test_reject_invalid_mime_type() -> None:
    """b) MIME invalide (text/plain) -> 400 (CA1)."""
    file = _make_upload(b"fake", filename="image.png", content_type="text/plain")

    with pytest.raises(HTTPException) as exc:
        await validate_file(file)

    assert exc.value.status_code == 400
    assert exc.value.detail == "Type MIME non autorisé."


@pytest.mark.asyncio
async def test_reject_oversized_file() -> None:
    """c) Taille dépassée (10 Mo + 1 octet) -> 413 (CA1)."""
    content = b"a" * (10 * 1024 * 1024 + 1)
    file = _make_upload(content, filename="big.png", content_type="image/png")

    with pytest.raises(HTTPException) as exc:
        await validate_file(file)

    assert exc.value.status_code == 413
    assert exc.value.detail == "Fichier trop volumineux (max 10 Mo)."


@pytest.mark.asyncio
async def test_reject_invalid_content() -> None:
    """d) Contenu invalide (bytes non-image avec extension .png) -> 400 (CA2/CA3)."""
    file = _make_upload(b"not an image", filename="fake.png", content_type="image/png")

    with pytest.raises(HTTPException) as exc:
        await validate_file(file)

    assert exc.value.status_code == 400
    assert exc.value.detail == "Contenu d'image invalide."


@pytest.mark.asyncio
async def test_reject_too_large_dimensions() -> None:
    """e) Dimensions trop grandes (5000x5000) -> 400 (CA2)."""
    content = _make_image_bytes(fmt="PNG", size=(5000, 5000))
    file = _make_upload(content, filename="huge.png", content_type="image/png")

    with pytest.raises(HTTPException) as exc:
        await validate_file(file)

    assert exc.value.status_code == 400
    assert exc.value.detail == "Dimensions d'image trop grandes."


@pytest.mark.asyncio
async def test_reject_empty_file() -> None:
    """f) Fichier vide (0 octet) -> 400 (CA2/CA3)."""
    file = _make_upload(b"", filename="empty.png", content_type="image/png")

    with pytest.raises(HTTPException) as exc:
        await validate_file(file)

    assert exc.value.status_code == 400
    assert exc.value.detail == "Contenu d'image invalide."


@pytest.mark.asyncio
async def test_accept_valid_png() -> None:
    """g) PNG valide -> retourne les bytes identiques (CA2/CA4)."""
    content = _make_image_bytes(fmt="PNG", size=(224, 224))
    file = _make_upload(content, filename="radio.png", content_type="image/png")

    result = await validate_file(file)

    assert result == content
    assert isinstance(result, bytes)


@pytest.mark.asyncio
async def test_accept_valid_jpeg() -> None:
    """h) JPEG valide -> retourne les bytes identiques (CA2/CA4)."""
    content = _make_image_bytes(fmt="JPEG", size=(224, 224))
    file = _make_upload(content, filename="radio.jpg", content_type="image/jpeg")

    result = await validate_file(file)

    assert result == content
    assert isinstance(result, bytes)


@pytest.mark.asyncio
async def test_reject_truncated_image() -> None:
    """Image tronquée (PNG coupé en plein milieu) -> 400."""
    content = _make_image_bytes(fmt="PNG", size=(224, 224))
    truncated = content[: len(content) // 2]
    file = _make_upload(truncated, filename="broken.png", content_type="image/png")

    with pytest.raises(HTTPException) as exc:
        await validate_file(file)

    assert exc.value.status_code == 400
    assert exc.value.detail == "Contenu d'image invalide."


@pytest.mark.asyncio
async def test_reject_real_format_mismatch_gif_named_png() -> None:
    """Vrai format non autorisé (GIF nommé .png) -> 400 (validation sur contenu réel)."""
    content = _make_image_bytes(fmt="GIF", size=(64, 64))
    file = _make_upload(content, filename="fake.png", content_type="image/png")

    with pytest.raises(HTTPException) as exc:
        await validate_file(file)

    assert exc.value.status_code == 400
    assert exc.value.detail == "Format réel non autorisé."
