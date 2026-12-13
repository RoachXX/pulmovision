"""Tests de l'US17 (T17.5) : rapport PDF et endpoint POST /report.

Lancer depuis le dossier api/ :  python -m pytest test_report.py -v
"""
import re
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader

from main import app

client = TestClient(app)

AVERTISSEMENT = "Prototype académique, ne remplace pas l'avis d'un médecin."
MODELE = "lxyuan/vit-xray-pneumonia-classification"


def _image(format_: str = "PNG") -> bytes:
    buf = BytesIO()
    Image.new("RGB", (200, 160), (120, 120, 120)).save(buf, format_)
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


def test_le_pdf_contient_limage_analysee():
    r = _envoyer()
    assert len(_lire_pdf(r).pages[0].images) == 1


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


def test_fichier_obligatoire():
    assert client.post("/report").status_code == 422