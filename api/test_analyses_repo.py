"""Tests des fonctions d'accès aux analyses (T13.1).

Lancement depuis le dossier api/ :
    pytest -v test_analyses_repo.py
"""

import pytest

import analyses_repo


def test_creer_puis_lire(creer_utilisateur):
    user_id = creer_utilisateur()
    analysis_id = analyses_repo.creer(user_id, "pneumonia", 0.94)

    analyse = analyses_repo.lire(analysis_id, user_id)
    assert analyse["label"] == "pneumonia"
    assert analyse["confidence"] == 0.94
    assert analyse["status"] == "pending"
    assert analyse["corrected_label"] is None
    assert analyse["reviewed_at"] is None
    assert analyse["created_at"]


def test_lister_de_la_plus_recente_a_la_plus_ancienne(creer_utilisateur):
    user_id = creer_utilisateur()
    premiere = analyses_repo.creer(user_id, "normal", 0.8)
    deuxieme = analyses_repo.creer(user_id, "pneumonia", 0.9)
    troisieme = analyses_repo.creer(user_id, "normal", 0.7)

    ids = [a["id"] for a in analyses_repo.lister(user_id)]
    assert ids == [troisieme, deuxieme, premiere]


def test_lister_respecte_la_limite(creer_utilisateur):
    user_id = creer_utilisateur()
    for _ in range(5):
        analyses_repo.creer(user_id, "normal", 0.5)
    assert len(analyses_repo.lister(user_id, limite=2)) == 2


def test_un_utilisateur_ne_voit_pas_les_analyses_d_un_autre(creer_utilisateur):
    alice = creer_utilisateur("alice@example.com")
    bob = creer_utilisateur("bob@example.com")
    analyse_d_alice = analyses_repo.creer(alice, "pneumonia", 0.95)

    assert analyses_repo.lire(analyse_d_alice, bob) is None
    assert analyses_repo.lister(bob) == []
    assert len(analyses_repo.lister(alice)) == 1


def test_lire_une_analyse_inexistante(creer_utilisateur):
    user_id = creer_utilisateur()
    assert analyses_repo.lire(12345, user_id) is None


@pytest.mark.parametrize("label", ["cancer", "", "Pneumonia", None])
def test_verdict_invalide_refuse(creer_utilisateur, label):
    user_id = creer_utilisateur()
    with pytest.raises(ValueError):
        analyses_repo.creer(user_id, label, 0.5)


@pytest.mark.parametrize("confiance", [1.5, -0.1, True, float("nan"), "0.9", None])
def test_probabilite_invalide_refusee(creer_utilisateur, confiance):
    user_id = creer_utilisateur()
    with pytest.raises(ValueError):
        analyses_repo.creer(user_id, "normal", confiance)


def test_les_valeurs_limites_sont_acceptees(creer_utilisateur):
    user_id = creer_utilisateur()
    assert analyses_repo.creer(user_id, "normal", 0)
    assert analyses_repo.creer(user_id, "pneumonia", 1)
