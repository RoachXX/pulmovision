"""Tests US18 (T18.4) : valider ou corriger le verdict, au niveau des données.

Lancement depuis le dossier api/ :
    pytest -v test_review.py
"""

import pytest

from db import connexion, maintenant
from review_service import (
    AnalyseIntrouvable,
    DecisionInvalide,
    corriger_analyse,
    valider_analyse,
)


@pytest.fixture
def creer_analyse():
    def _creer(user_id, label="pneumonia", confidence=0.9):
        with connexion() as conn:
            return conn.execute(
                "INSERT INTO analyses (user_id, created_at, label, confidence) VALUES (?, ?, ?, ?)",
                (user_id, maintenant(), label, confidence),
            ).lastrowid

    return _creer


def lire(analyse_id):
    with connexion() as conn:
        return dict(conn.execute("SELECT * FROM analyses WHERE id = ?", (analyse_id,)).fetchone())


def test_valider_marque_l_analyse_validee(creer_utilisateur, creer_analyse):
    user = creer_utilisateur()
    analyse = creer_analyse(user)
    resultat = valider_analyse(analyse, user)
    assert resultat["status"] == "validated"
    assert resultat["corrected_label"] is None
    assert resultat["reviewed_at"] is not None
    assert lire(analyse)["status"] == "validated"


def test_corriger_conserve_le_verdict_d_origine(creer_utilisateur, creer_analyse):
    user = creer_utilisateur()
    analyse = creer_analyse(user, label="pneumonia", confidence=0.8)
    resultat = corriger_analyse(analyse, user, "normal")
    assert resultat["status"] == "corrected"
    assert resultat["corrected_label"] == "normal"
    assert resultat["label"] == "pneumonia"
    assert resultat["confidence"] == 0.8
    assert resultat["reviewed_at"] is not None


def test_un_autre_utilisateur_ne_peut_pas_valider(creer_utilisateur, creer_analyse):
    proprietaire = creer_utilisateur("a@example.com")
    intrus = creer_utilisateur("b@example.com")
    analyse = creer_analyse(proprietaire)
    with pytest.raises(AnalyseIntrouvable):
        valider_analyse(analyse, intrus)
    assert lire(analyse)["status"] == "pending"


def test_un_autre_utilisateur_ne_peut_pas_corriger(creer_utilisateur, creer_analyse):
    proprietaire = creer_utilisateur("a@example.com")
    intrus = creer_utilisateur("b@example.com")
    analyse = creer_analyse(proprietaire, label="pneumonia")
    with pytest.raises(AnalyseIntrouvable):
        corriger_analyse(analyse, intrus, "normal")
    ligne = lire(analyse)
    assert ligne["status"] == "pending"
    assert ligne["corrected_label"] is None


def test_une_analyse_inexistante_est_introuvable(creer_utilisateur):
    user = creer_utilisateur()
    with pytest.raises(AnalyseIntrouvable):
        valider_analyse(999, user)


def test_un_verdict_corrige_invalide_est_refuse(creer_utilisateur, creer_analyse):
    user = creer_utilisateur()
    analyse = creer_analyse(user)
    with pytest.raises(DecisionInvalide):
        corriger_analyse(analyse, user, "cancer")
    assert lire(analyse)["status"] == "pending"


def test_corriger_avec_le_meme_verdict_est_refuse(creer_utilisateur, creer_analyse):
    user = creer_utilisateur()
    analyse = creer_analyse(user, label="normal")
    with pytest.raises(DecisionInvalide):
        corriger_analyse(analyse, user, "normal")
    assert lire(analyse)["status"] == "pending"