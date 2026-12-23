"""Tests de l'US17 (T17.5) : rapport PDF et endpoint POST /report.

Lancer depuis le dossier api/ :  python -m pytest test_report.py -v

L'analyse du modèle est simulée par défaut (le modèle fait environ 2 Go).
Pour tester avec le vrai modèle : définir RUN_REAL_MODEL=1 puis
    python -m pytest test_report.py -k vrai_modele -v
"""
import os
import re
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader

from main import app
import model_service
import report_pdf

_ANALYSER_REEL = model_service.analyser  # gardé pour le test d'intégration

client = TestClient(app)

AVERTISSEMENT = "Prototype académique, ne remplace pas l'avis d'un médecin."
MODELE = "lxyuan/vit-xray-pneumonia-classification"


@pytest.fixture(autouse=True)
def analyse_simulee(monkeypatch):
    """Simule l'analyse : les tests ne chargent pas le vrai modèle."""
    monkeypatch.setattr(model_service, "analyser",
                        lambda data: {"label": "pneumonia", "confidence": 0.94})
    monkeypatch.setattr(model_service, "expliquer", lambda data: _png_carte())


def _image(format_: str = "PNG") -> bytes:
    buf = BytesIO()
    Image.new("RGB", (200, 160), (120, 120, 120)).save(buf, format_)
    return buf.getvalue()


def _png_carte() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (224, 224), (200, 40, 40)).save(buf, "PNG")
    return buf.getvalue()


def _envoyer(nom: str = "radio.png", contenu: bytes | None = None, type_: str = "image/png"):
    contenu = _image() if contenu is None else contenu
    return client.post("/report", files={"file": (nom, contenu, type_)})


def _lire_pdf(reponse) -> PdfReader:
    return PdfReader(BytesIO(reponse.content))


def _texte(reponse) -> str:
    return "\n".join(page.extract_text() for page in _lire_pdf(reponse).pages)


# ---------- PDF valide ----------

def test_report_renvoie_un_pdf_valide():
    r = _envoyer()
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF-")
    assert len(_lire_pdf(r).pages) == 1  # s'ouvre avec un lecteur PDF


def test_report_accepte_un_jpeg():
    r = _envoyer("radio.jpg", _image("JPEG"), "image/jpeg")
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF-")


# ---------- Contenu attendu ----------

def test_le_pdf_contient_tous_les_champs():
    r = _envoyer()
    texte = _texte(r)
    assert "Identifiant d'analyse" in texte
    assert "Date et heure" in texte
    assert re.search(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}", texte)
    assert MODELE in texte
    assert re.search(r"(Normal|Pneumonie)", texte)
    assert re.search(r"\d{1,3} %", texte)  # probabilité en pourcentage
    assert AVERTISSEMENT in texte


@pytest.mark.parametrize("label, confiance, mot, autre, pourcent", [
    ("normal", 0.12, "Normal", "Pneumonie", r"\b12 %"),
    ("pneumonia", 0.87, "Pneumonie", "Normal", r"\b87 %"),
])
def test_le_pdf_reprend_le_resultat_de_l_analyse(monkeypatch, label, confiance, mot, autre, pourcent):
    # Le rapport doit afficher le même verdict et la même probabilité que l'analyse
    # (critère d'acceptation de l'US17) : il ne doit plus être codé en dur.
    monkeypatch.setattr(model_service, "analyser",
                        lambda data: {"label": label, "confidence": confiance})
    texte = _texte(_envoyer())
    assert mot in texte
    assert autre not in texte
    assert re.search(pourcent, texte)


def test_le_pdf_contient_limage_analysee():
    r = _envoyer()
    # >= 1 : la radio analysée, plus le logo dans l'en-tête
    assert len(_lire_pdf(r).pages[0].images) >= 1


def test_le_logo_est_dans_le_pdf(monkeypatch):
    avec = len(_lire_pdf(_envoyer()).pages[0].images)
    monkeypatch.setattr(report_pdf, "LOGO", Path("absent.png"))
    sans = len(_lire_pdf(_envoyer()).pages[0].images)
    assert avec == sans + 1


def test_lidentifiant_du_pdf_est_celui_du_nom_de_fichier():
    r = _envoyer()
    nom = re.search(r'filename="rapport_([0-9A-F]{12})\.pdf"', r.headers["content-disposition"])
    assert nom, r.headers["content-disposition"]
    assert nom.group(1) in _texte(r)


def test_deux_rapports_ont_des_identifiants_differents():
    a = _envoyer().headers["content-disposition"]
    b = _envoyer().headers["content-disposition"]
    assert a != b


# ---------- Aucune donnée nominative ----------

def test_aucun_nom_de_fichier_dans_le_pdf_ni_ses_metadonnees():
    r = _envoyer("patient_dupont_secret.png")
    pdf = _lire_pdf(r)
    tout = _texte(r) + " ".join(str(v) for v in (pdf.metadata or {}).values())
    for interdit in ("dupont", "secret", "patient_", ".png"):
        assert interdit.lower() not in tout.lower()
    assert b"dupont" not in r.content.lower()
    assert "dupont" not in r.headers["content-disposition"].lower()


def test_les_metadonnees_sont_fixes_sans_chemin_local():
    meta = _lire_pdf(_envoyer("C_Users_hanan_radio.png")).metadata
    assert meta.author == "PulmoVision"
    assert meta.creator == "PulmoVision"
    assert not re.search(r"[A-Za-z]:\\|/home/|/Users/", " ".join(str(v) for v in meta.values()))


def test_le_nom_du_fichier_renvoye_est_genere_par_lapi():
    r = _envoyer("mon_fichier_perso.png")
    assert re.fullmatch(r'attachment; filename="rapport_[0-9A-F]{12}\.pdf"',
                        r.headers["content-disposition"])


# ---------- Images invalides refusées ----------

@pytest.mark.parametrize("nom, contenu, type_", [
    ("faux.png", b"ceci n'est pas une image", "image/png"),
    ("vide.png", b"", "image/png"),
    ("corrompu.png", _image()[:60], "image/png"),
    ("texte.txt", b"bonjour", "text/plain"),
])
def test_image_invalide_refusee(nom, contenu, type_):
    r = _envoyer(nom, contenu, type_)
    assert r.status_code == 400
    assert r.headers["content-type"].startswith("application/json")
    assert "Traceback" not in r.text and "Error" not in r.text  # pas de détails internes


def test_fichier_trop_gros_refuse():
    # 10 Mo + 1 octet : même limite que /predict (US8)
    r = _envoyer("grosse.png", b"0" * (10 * 1024 * 1024 + 1), "image/png")
    assert r.status_code == 413
    assert "Traceback" not in r.text


def test_dimensions_excessives_refusees():
    buf = BytesIO()
    Image.new("RGB", (5000, 10)).save(buf, "PNG")
    r = _envoyer("large.png", buf.getvalue(), "image/png")
    assert r.status_code == 400
    assert "Traceback" not in r.text


def test_fichier_obligatoire():
    assert client.post("/report").status_code == 422


# ---------- Erreur interne : aucun détail ne fuit ----------

def test_erreur_interne_sans_details(monkeypatch):
    def boom(data):
        raise RuntimeError("secret interne")

    monkeypatch.setattr(model_service, "analyser", boom)
    # raise_server_exceptions=False : on veut la réponse 500, pas l'exception dans le test
    c = TestClient(app, raise_server_exceptions=False)
    r = c.post("/report", files={"file": ("radio.png", _image(), "image/png")})
    assert r.status_code == 500
    assert "secret interne" not in r.text
    assert "Traceback" not in r.text


# ---------- Intégration avec le vrai modèle (désactivée par défaut) ----------

@pytest.mark.skipif(not os.getenv("RUN_REAL_MODEL"),
                    reason="Charge le modèle de 2 Go : définir RUN_REAL_MODEL=1 pour l'activer")
def test_report_avec_le_vrai_modele(monkeypatch):
    monkeypatch.setattr(model_service, "analyser", _ANALYSER_REEL)
    r = _envoyer()
    assert r.status_code == 200
    assert re.search(r"(Normal|Pneumonie)", _texte(r))


# ---------- Modèle indisponible et carte en échec ----------

def test_modele_indisponible_renvoie_503_sans_details(monkeypatch):
    def indisponible(data):
        raise model_service.ModeleIndisponible("chemin secret")

    monkeypatch.setattr(model_service, "analyser", indisponible)
    r = _envoyer()
    assert r.status_code == 503
    assert "secret" not in r.text


def test_carte_en_echec_le_rapport_est_quand_meme_produit(monkeypatch):
    def boom(data):
        raise RuntimeError("calcul impossible")

    monkeypatch.setattr(model_service, "expliquer", boom)
    r = _envoyer()
    assert r.status_code == 200
    assert "non disponible" in " ".join(_texte(r).split())
