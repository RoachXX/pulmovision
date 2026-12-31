"""Tests US19 (T19.3) : statistiques du tableau de bord, au niveau des données.

Lancement depuis le dossier api/ :
    pytest -v test_stats.py
"""

import pytest

from db import connexion, maintenant
from stats_service import calculer


@pytest.fixture
def ajouter_analyse():
    def _ajouter(user_id, label="pneumonia", status="pending", corrected_label=None,
                 created_at="2026-12-14T09:30:00+00:00"):
        reviewed_at = None if status == "pending" else "2026-12-15T10:00:00+00:00"
        with connexion() as conn:
            conn.execute(
                "INSERT INTO analyses (user_id, created_at, label, confidence, status, "
                "corrected_label, reviewed_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (user_id, created_at, label, 0.9, status, corrected_label, reviewed_at),
            )

    return _ajouter


def test_un_utilisateur_sans_analyse_a_des_statistiques_vides(creer_utilisateur):
    stats = calculer(creer_utilisateur())
    assert stats["total"] == 0
    assert stats["pneumonies"] == 0
    assert stats["repartition"] == {"normal": 0, "pneumonia": 0}
    assert stats["part_validee"] == 0.0
    assert stats["par_semaine"] == []


def test_totaux_et_repartition(creer_utilisateur, ajouter_analyse):
    user = creer_utilisateur()
    ajouter_analyse(user, label="pneumonia")
    ajouter_analyse(user, label="pneumonia")
    ajouter_analyse(user, label="normal")
    stats = calculer(user)
    assert stats["total"] == 3
    assert stats["pneumonies"] == 2
    assert stats["repartition"] == {"normal": 1, "pneumonia": 2}


def test_le_verdict_corrige_remplace_celui_du_modele(creer_utilisateur, ajouter_analyse):
    user = creer_utilisateur()
    ajouter_analyse(user, label="pneumonia", status="corrected", corrected_label="normal")
    ajouter_analyse(user, label="normal", status="corrected", corrected_label="pneumonia")
    stats = calculer(user)
    assert stats["repartition"] == {"normal": 1, "pneumonia": 1}
    assert stats["corrigees"] == 2


def test_la_part_validee_est_calculee_sur_le_total(creer_utilisateur, ajouter_analyse):
    user = creer_utilisateur()
    ajouter_analyse(user, status="validated")
    ajouter_analyse(user, status="pending")
    ajouter_analyse(user, status="corrected", corrected_label="normal")
    ajouter_analyse(user, status="validated")
    stats = calculer(user)
    assert stats["validees"] == 2
    assert stats["en_attente"] == 1
    assert stats["part_validee"] == pytest.approx(0.5)


def test_les_statistiques_sont_isolees_entre_utilisateurs(creer_utilisateur, ajouter_analyse):
    a = creer_utilisateur("a@example.com")
    b = creer_utilisateur("b@example.com")
    ajouter_analyse(a, label="pneumonia")
    ajouter_analyse(a, label="pneumonia")
    ajouter_analyse(b, label="normal")
    assert calculer(a)["total"] == 2
    assert calculer(a)["pneumonies"] == 2
    assert calculer(b)["total"] == 1
    assert calculer(b)["pneumonies"] == 0


def test_analyses_par_semaine_avec_semaines_vides(creer_utilisateur, ajouter_analyse):
    user = creer_utilisateur()
    ajouter_analyse(user, created_at="2026-12-01T08:00:00+00:00")  # mardi, semaine du 30/11
    ajouter_analyse(user, created_at="2026-12-06T23:59:00+00:00")  # dimanche, même semaine
    ajouter_analyse(user, created_at="2026-12-16T10:00:00+00:00")  # mercredi, semaine du 14/12
    assert calculer(user)["par_semaine"] == [
        {"debut": "2026-11-30", "nombre": 2},
        {"debut": "2026-12-07", "nombre": 0},
        {"debut": "2026-12-14", "nombre": 1},
    ]

def test_la_periode_limite_les_statistiques(creer_utilisateur, ajouter_analyse):
    user = creer_utilisateur()
    ajouter_analyse(user, label="normal", created_at=maintenant())
    ajouter_analyse(user, label="pneumonia", created_at="2020-01-06T09:00:00+00:00")
    assert calculer(user)["total"] == 2
    recent = calculer(user, 7)
    assert recent["total"] == 1
    assert recent["repartition"] == {"normal": 1, "pneumonia": 0}
    assert recent["proba_moyenne"] == pytest.approx(0.9)
    assert recent["detail_semaines"][0]["normal"] == 1


def test_analyses_par_jour_avec_jours_vides(creer_utilisateur, ajouter_analyse):
    user = creer_utilisateur()
    ajouter_analyse(user, label="normal", created_at="2026-12-01T08:00:00+00:00")
    ajouter_analyse(user, label="pneumonia", created_at="2026-12-03T10:00:00+00:00")
    assert calculer(user)["detail_jours"] == [
        {"debut": "2026-12-01", "normal": 1, "pneumonia": 0},
        {"debut": "2026-12-02", "normal": 0, "pneumonia": 0},
        {"debut": "2026-12-03", "normal": 0, "pneumonia": 1},
    ]
