"""Tests US18 (T18.3) : statut de relecture et verdict final dans le rapport PDF.

Lancement depuis le dossier api/ :
    pytest -v test_report_statut.py
"""

from datetime import datetime
from io import BytesIO

import pytest
from PIL import Image
from pypdf import PdfReader

from report_pdf import build_report

DATE = datetime(2026, 12, 18, 9, 30)
DECISION = datetime(2026, 12, 18, 10, 15)


def _texte(pdf: bytes) -> str:
    lecteur = PdfReader(BytesIO(pdf))
    return " ".join(page.extract_text() for page in lecteur.pages)


def _image():
    return Image.new("RGB", (64, 64), color=(128, 128, 128))


def _rapport(**options):
    pdf, _ = build_report(_image(), "pneumonia", 0.9, analysis_id="ABC123", created_at=DATE, **options)
    return pdf


def test_sans_statut_le_rapport_ne_change_pas():
    texte = _texte(_rapport())
    assert "Pneumonie" in texte
    assert "Statut" not in texte
    assert "Verdict final" not in texte


def test_en_attente_affiche_le_statut_sans_verdict_final():
    texte = _texte(_rapport(statut="pending"))
    assert "En attente de relecture" in texte
    assert "Verdict final" not in texte
    assert "Date de la décision" not in texte


def test_validee_reprend_le_verdict_du_modele():
    texte = _texte(_rapport(statut="validated", date_decision=DECISION))
    assert "Validé par un relecteur" in texte
    assert "Verdict final (relecteur)" in texte
    assert "18/12/2026 10:15" in texte


def test_corrigee_affiche_le_verdict_d_origine_et_le_verdict_final():
    texte = _texte(_rapport(statut="corrected", verdict_corrige="normal", date_decision=DECISION))
    assert "Corrigé par un relecteur" in texte
    assert "Pneumonie" in texte  # verdict d'origine du modèle, conservé
    assert "Verdict final (relecteur)" in texte
    assert "Normal" in texte


def test_le_rapport_garde_l_avertissement_et_ne_parle_pas_de_validation_clinique():
    texte = _texte(_rapport(statut="validated"))
    assert "Prototype académique" in texte
    assert "diagnostic" not in texte.lower().replace("avis d'un médecin", "")


def test_une_correction_sans_verdict_est_refusee():
    with pytest.raises(ValueError):
        _rapport(statut="corrected")


def test_un_statut_inconnu_est_refuse():
    with pytest.raises(ValueError):
        _rapport(statut="approuvee")