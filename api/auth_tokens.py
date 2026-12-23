"""Utilitaires JWT partagés par l'inscription, la connexion et la protection des routes (US11).

Le secret est lu uniquement dans JWT_SECRET : aucune valeur par défaut n'est autorisée.
"""

import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import HTTPException

ALGORITHME = "HS256"
DUREE_MINUTES = 60

_ERREUR_JETON = HTTPException(
    status_code=401,
    detail="Jeton invalide ou expiré.",
    headers={"WWW-Authenticate": "Bearer"},
)


def secret_jwt() -> str:
    """Retourne le secret JWT ou échoue clairement si JWT_SECRET est absent."""
    secret = os.getenv("JWT_SECRET")
    if not secret:
        raise RuntimeError(
            "JWT_SECRET est obligatoire : définissez la variable d'environnement JWT_SECRET."
        )
    return secret


def creer_jeton_utilisateur(utilisateur_id: int, email: str) -> str:
    """Crée un jeton valable 60 minutes pour l'utilisateur indiqué."""
    return jwt.encode(
        {
            "sub": str(utilisateur_id),
            "email": email,
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=DUREE_MINUTES),
        },
        secret_jwt(),
        algorithm=ALGORITHME,
    )


def decoder_jeton(jeton: str) -> dict:
    """Décodage strict du jeton ; toute erreur de jeton devient une 401 générique.

    L'absence de JWT_SECRET n'est pas attrapée : elle doit échouer clairement.
    """
    secret = secret_jwt()
    try:
        charge = jwt.decode(
            jeton,
            secret,
            algorithms=[ALGORITHME],
            options={"require": ["exp", "iat", "sub", "email"]},
        )
    except Exception:
        raise _ERREUR_JETON
    try:
        utilisateur_id = int(charge["sub"])
        email = charge["email"]
    except (KeyError, TypeError, ValueError):
        raise _ERREUR_JETON
    if not isinstance(email, str):
        raise _ERREUR_JETON
    return {"id": utilisateur_id, "email": email}
