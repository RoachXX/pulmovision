"""Routeur US11 : inscription et connexion par e-mail et mot de passe."""

import re
import sqlite3

import bcrypt
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from auth_tokens import creer_jeton_utilisateur
from db import connexion, maintenant

router = APIRouter(prefix="/auth", tags=["authentification"])

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MOT_DE_PASSE_ERREUR = (
    "E-mail ou mot de passe incorrect."
)
INSCRIPTION_ERREUR = "Impossible de créer le compte."
# Hash factice constant (même coût bcrypt) pour éviter l'énumération par le temps.
_HASH_FACTICE = bcrypt.hashpw(b"mot-de-passe-factice-us11", bcrypt.gensalt()).decode("ascii")


class Inscription(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)


class Connexion(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


def _email_valide(email: str) -> bool:
    return bool(EMAIL_RE.fullmatch(email.strip()))


@router.post("/register")
def inscrire(donnees: Inscription) -> dict:
    """Crée un utilisateur (un seul rôle) avec un mot de passe haché bcrypt."""
    email = donnees.email.strip().lower()
    if not _email_valide(email):
        raise HTTPException(status_code=400, detail="Adresse e-mail invalide.")

    mot_de_passe = donnees.password.encode("utf-8")
    if len(mot_de_passe) > 72:
        raise HTTPException(status_code=400, detail="Mot de passe trop long.")
    hash_bytes = bcrypt.hashpw(mot_de_passe, bcrypt.gensalt())
    password_hash = hash_bytes.decode("ascii")
    try:
        with connexion() as conn:
            curseur = conn.execute(
                "INSERT INTO users (email, password_hash, created_at) VALUES (?, ?, ?)",
                (email, password_hash, maintenant()),
            )
            utilisateur_id = curseur.lastrowid
    except sqlite3.IntegrityError:
        # Message générique : on ne révèle pas si l'e-mail existe déjà.
        raise HTTPException(status_code=400, detail=INSCRIPTION_ERREUR)

    return {"id": utilisateur_id, "email": email}


@router.post("/login")
def connecter(donnees: Connexion) -> dict:
    """Vérifie les identifiants et renvoie un JWT valable 60 minutes.

    Le message d'erreur est identique pour un e-mail inconnu et un mauvais mot de passe.
    """
    email = donnees.email.strip().lower()
    erreur = HTTPException(status_code=401, detail=MOT_DE_PASSE_ERREUR)

    with connexion() as conn:
        ligne = conn.execute(
            "SELECT id, email, password_hash FROM users WHERE email = ?", (email,)
        ).fetchone()

    hash_a_verifier = ligne["password_hash"] if ligne is not None else _HASH_FACTICE
    try:
        valide = bcrypt.checkpw(donnees.password.encode("utf-8"), hash_a_verifier.encode("ascii"))
    except (ValueError, TypeError):
        valide = False
    if ligne is None or not valide:
        raise erreur

    jeton = creer_jeton_utilisateur(ligne["id"], ligne["email"])
    return {"access_token": jeton, "token_type": "bearer", "expires_in": 60 * 60}
