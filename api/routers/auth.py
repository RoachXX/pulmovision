"""Routeur US11 : inscription, connexion et mot de passe oublié.

Mot de passe oublié en MODE DÉMO : aucun e-mail n'est envoyé, le lien de réinitialisation
est écrit dans le terminal de l'API. À remplacer par un envoi d'e-mail avant tout usage réel.
L'adresse de l'interface se règle avec FRONTEND_URL (par défaut http://localhost:8501).
"""

import hashlib
import logging
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from auth_tokens import creer_jeton_utilisateur
from current_user import get_current_user
from db import connexion, maintenant

router = APIRouter(prefix="/auth", tags=["authentification"])
logger = logging.getLogger("pulmovision")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MOT_DE_PASSE_ERREUR = (
    "E-mail ou mot de passe incorrect."
)
INSCRIPTION_ERREUR = "Un compte existe déjà avec cette adresse e-mail."
DEMANDE_MESSAGE = "Si un compte existe pour cette adresse, un lien de réinitialisation a été créé."
LIEN_ERREUR = "Lien invalide ou expiré."
DUREE_LIEN_MINUTES = 30
# Hash factice constant (même coût bcrypt) pour éviter l'énumération par le temps.
_HASH_FACTICE = bcrypt.hashpw(b"mot-de-passe-factice-us11", bcrypt.gensalt()).decode("ascii")


class Inscription(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    prenom: str = Field(default="", max_length=60)
    nom: str = Field(default="", max_length=60)


class Profil(BaseModel):
    prenom: str = Field(min_length=1, max_length=60)
    nom: str = Field(min_length=1, max_length=60)


class Connexion(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class DemandeReinitialisation(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class Reinitialisation(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(min_length=8, max_length=128)


def _empreinte(jeton: str) -> str:
    return hashlib.sha256(jeton.encode("utf-8")).hexdigest()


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
                "INSERT INTO users (email, password_hash, created_at, prenom, nom) "
                "VALUES (?, ?, ?, ?, ?)",
                (email, password_hash, maintenant(), donnees.prenom.strip(), donnees.nom.strip()),
            )
            utilisateur_id = curseur.lastrowid
    except sqlite3.IntegrityError:
        # Message explicite, au choix de l'équipe : il révèle que l'adresse est déjà inscrite.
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
            "SELECT id, email, password_hash, prenom, nom FROM users WHERE email = ?", (email,)
        ).fetchone()

    hash_a_verifier = ligne["password_hash"] if ligne is not None else _HASH_FACTICE
    try:
        valide = bcrypt.checkpw(donnees.password.encode("utf-8"), hash_a_verifier.encode("ascii"))
    except (ValueError, TypeError):
        valide = False
    if ligne is None or not valide:
        raise erreur

    jeton = creer_jeton_utilisateur(ligne["id"], ligne["email"])
    return {"access_token": jeton, "token_type": "bearer", "expires_in": 60 * 60,
            "prenom": ligne["prenom"], "nom": ligne["nom"]}


@router.put("/profile")
def modifier_profil(donnees: Profil, utilisateur: dict = Depends(get_current_user)) -> dict:
    """Enregistre le prénom et le nom de l'utilisateur connecté (et de lui seul)."""
    prenom, nom = donnees.prenom.strip(), donnees.nom.strip()
    if not prenom or not nom:
        raise HTTPException(status_code=400, detail="Saisissez votre prénom et votre nom.")
    with connexion() as conn:
        conn.execute("UPDATE users SET prenom = ?, nom = ? WHERE id = ?",
                     (prenom, nom, utilisateur["id"]))
    return {"prenom": prenom, "nom": nom}


@router.post("/forgot-password")
def demander_reinitialisation(donnees: DemandeReinitialisation) -> dict:
    """Crée un lien à usage unique. La réponse est la même que le compte existe ou non."""
    email = donnees.email.strip().lower()
    with connexion() as conn:
        ligne = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if ligne is not None:
            jeton = secrets.token_urlsafe(32)
            expiration = datetime.now(timezone.utc) + timedelta(minutes=DUREE_LIEN_MINUTES)
            # Une nouvelle demande annule les liens précédents.
            conn.execute(
                "UPDATE password_resets SET used_at = ? WHERE user_id = ? AND used_at IS NULL",
                (maintenant(), ligne["id"]),
            )
            conn.execute(
                "INSERT INTO password_resets (user_id, token_hash, expires_at) VALUES (?, ?, ?)",
                (ligne["id"], _empreinte(jeton), expiration.isoformat(timespec="seconds")),
            )
    if ligne is not None:
        adresse = os.getenv("FRONTEND_URL", "http://localhost:8501").rstrip("/")
        # MODE DÉMO uniquement : un vrai service enverrait ce lien par e-mail.
        logger.warning("Lien de réinitialisation (mode démo) : %s/?reset=%s", adresse, jeton)
    return {"message": DEMANDE_MESSAGE}


@router.post("/reset-password")
def reinitialiser(donnees: Reinitialisation) -> dict:
    """Change le mot de passe si le lien est valide, non expiré et jamais utilisé."""
    mot_de_passe = donnees.password.encode("utf-8")
    if len(mot_de_passe) > 72:
        raise HTTPException(status_code=400, detail="Mot de passe trop long.")
    password_hash = bcrypt.hashpw(mot_de_passe, bcrypt.gensalt()).decode("ascii")
    empreinte = _empreinte(donnees.token)

    with connexion() as conn:
        # La mise à jour conditionnelle garantit un seul usage, même avec deux requêtes simultanées.
        curseur = conn.execute(
            "UPDATE password_resets SET used_at = ? "
            "WHERE token_hash = ? AND used_at IS NULL AND expires_at > ?",
            (maintenant(), empreinte, maintenant()),
        )
        if curseur.rowcount != 1:
            raise HTTPException(status_code=400, detail=LIEN_ERREUR)
        conn.execute(
            "UPDATE users SET password_hash = ? "
            "WHERE id = (SELECT user_id FROM password_resets WHERE token_hash = ?)",
            (password_hash, empreinte),
        )
    return {"message": "Mot de passe modifié."}
