"""Accès à la base SQLite (Sprint 3, tâche S6).

Schéma commun à toute l'équipe (figé au jour 1 ; toute modification passe par la PO) :

    users     identifiant, e-mail (unique), mot de passe haché, date de création, prénom, nom
    analyses  identifiant, utilisateur, date, verdict du modèle, probabilité, statut,
              verdict corrigé, date de la décision
    password_resets
              utilisateur, empreinte du jeton (jamais le jeton), expiration, date d'utilisation

Règles :
- pour les analyses, seuls les RÉSULTATS sont enregistrés : jamais d'image ni de donnée patient ;
- le compte du médecin contient son prénom et son nom, pour l'affichage ;
- toutes les requêtes SQL sont paramétrées (jamais de texte saisi concaténé dans une requête) ;
- le fichier de la base n'est jamais versionné (voir .gitignore).

Le chemin de la base se règle avec la variable d'environnement DATABASE_PATH (utilisée par
les tests). La base et ses tables sont créées automatiquement à la première connexion.

Utilisation :
    from db import connexion
    with connexion() as conn:
        conn.execute("SELECT ... WHERE id = ?", (identifiant,))
"""

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

CHEMIN_PAR_DEFAUT = Path(__file__).parent / "data" / "pulmovision.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at    TEXT NOT NULL,
    prenom        TEXT NOT NULL DEFAULT '',
    nom           TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS analyses (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users (id),
    created_at      TEXT NOT NULL,
    label           TEXT NOT NULL CHECK (label IN ('normal', 'pneumonia')),
    confidence      REAL NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    status          TEXT NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'validated', 'corrected')),
    corrected_label TEXT CHECK (corrected_label IN ('normal', 'pneumonia')),
    reviewed_at     TEXT
);

CREATE INDEX IF NOT EXISTS idx_analyses_user_date ON analyses (user_id, created_at);

CREATE TABLE IF NOT EXISTS password_resets (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users (id),
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TEXT NOT NULL,
    used_at    TEXT
);
"""

_chemins_initialises = set()


def maintenant() -> str:
    """Date et heure UTC au format ISO 8601, par exemple 2026-12-14T09:30:00+00:00."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connexion():
    """Ouvre une connexion, valide les changements à la sortie (annule en cas d'erreur) et la ferme."""
    chemin = Path(os.getenv("DATABASE_PATH", str(CHEMIN_PAR_DEFAUT)))
    chemin.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(chemin)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        if str(chemin) not in _chemins_initialises:
            conn.executescript(SCHEMA)
            # Base créée avant l'ajout du nom et du prénom : on ajoute les colonnes.
            colonnes = {c["name"] for c in conn.execute("PRAGMA table_info(users)")}
            for colonne in ("prenom", "nom"):
                if colonne not in colonnes:
                    conn.execute(f"ALTER TABLE users ADD COLUMN {colonne} TEXT NOT NULL DEFAULT ''")
            _chemins_initialises.add(str(chemin))
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
