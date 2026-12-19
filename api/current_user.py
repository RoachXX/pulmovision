"""Point d'entrée unique pour connaître l'utilisateur connecté (contrat avec l'US11)."""

from typing import Optional

from fastapi import HTTPException, Request


def _utilisateur_depuis_la_requete(request: Request) -> Optional[dict]:
    """À REMPLACER par l'US11 (Imane, T11.2).

    À faire : lire l'en-tête « Authorization: Bearer <jeton> », vérifier le JWT (signature,
    expiration), vérifier que l'utilisateur existe dans la table users, puis renvoyer
    {"id": <int>, "email": <str>}. Renvoyer None si aucun jeton n'est fourni.
    En attendant, personne n'est identifié.
    """
    return None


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