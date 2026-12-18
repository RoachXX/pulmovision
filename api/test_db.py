"""Tests du socle base de données (S6) : création du schéma et contraintes.

Lancement depuis le dossier api/ :
    pytest -v test_db.py
"""

import sqlite3

import pytest

from db import connexion, maintenant


def test_les_tables_sont_creees_automatiquement():
    with connexion() as conn:
        tables = {
            ligne["name"]
            for ligne in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
    assert {"users", "analyses"} <= tables


def test_la_table_analyses_ne_contient_aucune_image():
    with connexion() as conn:
        colonnes = {ligne["name"] for ligne in conn.execute("PRAGMA table_info(analyses)")}
    assert colonnes == {
        "id", "user_id", "created_at", "label", "confidence",
        "status", "corrected_label", "reviewed_at",
    }


def test_l_email_est_unique(creer_utilisateur):
    creer_utilisateur("a@example.com")
    with pytest.raises(sqlite3.IntegrityError):
        creer_utilisateur("a@example.com")


def test_une_analyse_exige_un_utilisateur_existant():
    with pytest.raises(sqlite3.IntegrityError):
        with connexion() as conn:
            conn.execute(
                "INSERT INTO analyses (user_id, created_at, label, confidence) VALUES (?, ?, ?, ?)",
                (999, maintenant(), "normal", 0.5),
            )


def test_un_verdict_invalide_est_refuse(creer_utilisateur):
    user_id = creer_utilisateur()
    with pytest.raises(sqlite3.IntegrityError):
        with connexion() as conn:
            conn.execute(
                "INSERT INTO analyses (user_id, created_at, label, confidence) VALUES (?, ?, ?, ?)",
                (user_id, maintenant(), "cancer", 0.5),
            )


def test_une_probabilite_hors_limites_est_refusee(creer_utilisateur):
    user_id = creer_utilisateur()
    with pytest.raises(sqlite3.IntegrityError):
        with connexion() as conn:
            conn.execute(
                "INSERT INTO analyses (user_id, created_at, label, confidence) VALUES (?, ?, ?, ?)",
                (user_id, maintenant(), "normal", 1.5),
            )


def test_le_statut_par_defaut_est_en_attente(creer_utilisateur):
    user_id = creer_utilisateur()
    with connexion() as conn:
        conn.execute(
            "INSERT INTO analyses (user_id, created_at, label, confidence) VALUES (?, ?, ?, ?)",
            (user_id, maintenant(), "pneumonia", 0.9),
        )
        statut = conn.execute("SELECT status FROM analyses").fetchone()["status"]
    assert statut == "pending"
