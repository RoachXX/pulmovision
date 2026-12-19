"""Point d'entrée unique pour connaître l'utilisateur connecté (contrat avec l'US11)."""

from typing import Optional

from fastapi import HTTPException, Request


def _utilisateur_depuis_la_requete(request: Request) -> Optional[dict]:
    """Lit le JWT Bearer, vérifie la signature/expiration et l'existence de l'utilisateur."""
    from auth_tokens import decoder_jeton
    from db import connexion

    autorisation = request.headers.get("Authorization", "")
    if not autorisation.startswith("Bearer "):
        return None
    jeton = autorisation[7:].strip()
    if not jeton:
        return None

    utilisateur = decoder_jeton(jeton)
    with connexion() as conn:
        ligne = conn.execute(
            "SELECT id, email FROM users WHERE id = ?", (utilisateur["id"],)
        ).fetchone()
    if ligne is None or ligne["email"] != utilisateur["email"]:
        raise HTTPException(
            status_code=401,
            detail="Jeton invalide ou expiré.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {"id": ligne["id"], "email": ligne["email"]}


def get_current_user_optional(request: Request) -> Optional[dict]:
    """Utilisateur connecté, ou None (pour les endpoints qui fonctionnent aussi sans connexion)."""
    return _utilisateur_depuis_la_requete(request)


def get_current_user(request: Request) -> dict:
    """Utilisateur connecté ; erreur 401 sinon."""
    utilisateur = _utilisateur_depuis_la_requete(request)
    if utilisateur is None:
        raise HTTPException(
            status_code=401,
            detail="Authentification requise.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return utilisateur