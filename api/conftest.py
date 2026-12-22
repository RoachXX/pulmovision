"""Configuration commune des tests de l'API."""

import os

import pytest

# La limite de requêtes (US12) est lue à l'import de security.py. On la relève pour les tests,
# afin que l'application réelle ne renvoie pas d'erreur 429 pendant la suite de tests.
# Les tests de l'US12 fixent leur propre limite et ne sont pas concernés.
os.environ.setdefault("RATE_LIMIT_MAX", "1000")
os.environ.setdefault("AUTH_RATE_LIMIT_MAX", "1000")
# L'US11 lit JWT_SECRET à l'émission/validation des jetons : valeur de test, jamais en dépôt.
os.environ.setdefault("JWT_SECRET", "secret-de-test-us11")


@pytest.fixture(autouse=True)
def utilisateur_connecte_par_defaut():
    """Les tests des autres US restent connectés ; les tests US11 retirent la surcharge."""
    from current_user import get_current_user, get_current_user_optional
    from main import app

    utilisateur = {"id": 1, "email": "test@example.com"}
    app.dependency_overrides[get_current_user] = lambda: utilisateur
    app.dependency_overrides[get_current_user_optional] = lambda: utilisateur
    yield
    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(get_current_user_optional, None)


@pytest.fixture(autouse=True)
def base_temporaire(tmp_path, monkeypatch):
    """Chaque test travaille sur sa propre base SQLite, jamais sur celle de développement."""
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))


@pytest.fixture(autouse=True)
def pas_de_gemini_reel(monkeypatch):
    """Aucun test n'appelle le vrai Gemini, même si GEMINI_API_KEY est définie."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


@pytest.fixture(autouse=True)
def reinitialiser_rate_limit():
    """Reinitialise les compteurs de limitation entre les tests (evite les 429 parasites)."""
    from security import RateLimitMiddleware

    def _reset(app):
        if getattr(app, "middleware_stack", None) is None:
            app.build_middleware_stack()
        stack = getattr(app, "middleware_stack", None)
        while stack is not None:
            if isinstance(stack, RateLimitMiddleware):
                stack.reset()
            stack = getattr(stack, "app", None)

    try:
        from main import app

        _reset(app)
    except Exception:
        pass
    yield
    try:
        from main import app

        _reset(app)
    except Exception:
        pass


@pytest.fixture
def creer_utilisateur():
    """Insère un utilisateur de test et renvoie son identifiant (utile aux tests de toutes les stories)."""
    from db import connexion, maintenant

    def _creer(email="test@example.com"):
        with connexion() as conn:
            curseur = conn.execute(
                "INSERT INTO users (email, password_hash, created_at) VALUES (?, ?, ?)",
                (email, "hash-de-test", maintenant()),
            )
            return curseur.lastrowid

    return _creer