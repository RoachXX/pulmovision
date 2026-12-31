"""Tests du mot de passe oublié (mode démo)."""

import logging
import re

from fastapi.testclient import TestClient

from db import connexion
from main import app

client = TestClient(app)
EMAIL, ANCIEN, NOUVEAU = "reset@example.com", "ancienmotdepasse", "nouveaumotdepasse"


def _inscrire():
    assert client.post("/auth/register", json={"email": EMAIL, "password": ANCIEN}).status_code == 200


def _demander(caplog, email=EMAIL):
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="pulmovision"):
        reponse = client.post("/auth/forgot-password", json={"email": email})
    trouve = re.search(r"\?reset=([\w-]+)", caplog.text)
    return reponse, trouve.group(1) if trouve else None


def _changer(jeton, password=NOUVEAU):
    return client.post("/auth/reset-password", json={"token": jeton, "password": password})


def _connexion(password):
    return client.post("/auth/login", json={"email": EMAIL, "password": password}).status_code


def test_parcours_complet(caplog):
    _inscrire()
    reponse, jeton = _demander(caplog)
    assert reponse.status_code == 200 and jeton
    assert _changer(jeton).status_code == 200
    assert _connexion(ANCIEN) == 401
    assert _connexion(NOUVEAU) == 200


def test_email_inconnu_meme_reponse_sans_lien(caplog):
    _inscrire()
    connu, _ = _demander(caplog)
    inconnu, jeton = _demander(caplog, "personne@example.com")
    assert inconnu.status_code == 200
    assert inconnu.json() == connu.json()
    assert jeton is None


def test_lien_utilisable_une_seule_fois(caplog):
    _inscrire()
    _, jeton = _demander(caplog)
    assert _changer(jeton).status_code == 200
    assert _changer(jeton, "encoreunautre").status_code == 400
    assert _connexion(NOUVEAU) == 200


def test_lien_expire(caplog):
    _inscrire()
    _, jeton = _demander(caplog)
    with connexion() as conn:
        conn.execute("UPDATE password_resets SET expires_at = '2000-01-01T00:00:00+00:00'")
    assert _changer(jeton).status_code == 400
    assert _connexion(ANCIEN) == 200


def test_nouvelle_demande_annule_l_ancien_lien(caplog):
    _inscrire()
    _, premier = _demander(caplog)
    _, second = _demander(caplog)
    assert _changer(premier).status_code == 400
    assert _changer(second).status_code == 200


def test_le_jeton_n_est_pas_stocke_en_clair(caplog):
    _inscrire()
    _, jeton = _demander(caplog)
    with connexion() as conn:
        ligne = conn.execute("SELECT token_hash FROM password_resets").fetchone()
    assert ligne["token_hash"] != jeton


def test_mot_de_passe_trop_court(caplog):
    _inscrire()
    _, jeton = _demander(caplog)
    assert _changer(jeton, "court").status_code == 422
    assert _changer(jeton).status_code == 200
