"""Tests du parcours complet de l'US6 (T6.6) avec de vraies radiographies.

Les radiographies ne sont JAMAIS dans le dépôt. Elles sont lues dans un dossier local :
    C:\\Users\\<vous>\\radios_test   (ou le dossier donné par la variable PULMOVISION_RADIOS)
avec deux fichiers :
    normal.png      une radiographie que le modèle classe « normal »
    pneumonia.png   une radiographie que le modèle classe « pneumonia »
Sans ce dossier, les tests sont ignorés (skipped).

Lancement depuis le dossier api/ (-s affiche les temps mesurés) :
    pytest test_parcours.py -v -s
"""

import os
import statistics
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import model_service
from main import app

DOSSIER = Path(os.getenv("PULMOVISION_RADIOS", str(Path.home() / "radios_test")))
CAS = [("normal.png", "normal"), ("pneumonia.png", "pneumonia")]
SEUIL_SECONDES = 5.0
NB_MESURES = 5

pytestmark = pytest.mark.skipif(
    not all((DOSSIER / nom).exists() for nom, _ in CAS),
    reason="Radiographies locales absentes (dossier radios_test).",
)

client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def modele_charge():
    """Charge le modèle avant les mesures, comme le fait l'API au démarrage."""
    model_service.charger()


def _envoyer(nom: str):
    donnees = (DOSSIER / nom).read_bytes()
    debut = time.perf_counter()
    reponse = client.post("/predict", files={"file": ("image", donnees, "image/png")})
    return reponse, time.perf_counter() - debut


@pytest.mark.parametrize("nom,attendu", CAS)
def test_parcours_complet_deux_classes(nom, attendu):
    reponse, duree = _envoyer(nom)
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["label"] == attendu
    assert 0.0 <= corps["confidence"] <= 1.0
    assert duree < SEUIL_SECONDES


@pytest.mark.parametrize("nom,attendu", CAS)
def test_temps_de_reponse(nom, attendu):
    durees = []
    for _ in range(NB_MESURES):
        reponse, duree = _envoyer(nom)
        assert reponse.status_code == 200
        durees.append(duree)
    print(
        f"\n[temps de réponse] {nom} : moyenne {statistics.mean(durees):.2f} s, "
        f"maximum {max(durees):.2f} s sur {NB_MESURES} requêtes"
    )
    assert max(durees) < SEUIL_SECONDES