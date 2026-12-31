"""US12 : en-têtes de sécurité HTTP et limitation des requêtes.

Deux middlewares, branchés dans main.py.

Limites connues (acceptables pour un prototype) :
- les deux compteurs sont en mémoire et propres à un processus : un pour /predict et /report,
  un autre, indépendant, pour /auth/login et /auth/register ;
- la limite est appliquée par adresse IP du client dans chaque compteur. L'interface Streamlit
  appelle l'API depuis son propre serveur : tous les utilisateurs partagent donc la même adresse
  et le même compteur au sein de chaque catégorie. Une limite par utilisateur reste possible.
"""

import os
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

# --------------------------------------------------------------------------- en-têtes
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",   # interdit au navigateur de deviner le type de contenu
    "X-Frame-Options": "DENY",             # interdit d'afficher l'API dans une iframe
    "Referrer-Policy": "no-referrer",      # ne transmet pas l'adresse de provenance
    "Cache-Control": "no-store",           # les résultats d'analyse ne doivent pas être mis en cache
}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Ajoute les en-têtes de sécurité à toutes les réponses, y compris les erreurs."""

    async def dispatch(self, request, call_next):
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            if name not in response.headers:
                response.headers[name] = value
        return response


# ------------------------------------------------------------- limitation des requêtes
AUTH_RATE_LIMITED_PATHS = {
    "/auth/login", "/auth/register", "/auth/forgot-password", "/auth/reset-password",
}
API_RATE_LIMITED_PATHS = {"/predict", "/report", "/explain"}
DEFAULT_MAX_REQUESTS = int(os.getenv("RATE_LIMIT_MAX", "20"))
DEFAULT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW", "60"))
DEFAULT_AUTH_MAX_REQUESTS = int(os.getenv("AUTH_RATE_LIMIT_MAX", "10"))


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Limite les POST /predict et /report, et s?parement les POST /auth/*, par IP.

    Au-del? de la limite : erreur 429 avec l'en-t?te Retry-After (secondes ? attendre).
    Le compteur /auth/* est distinct de celui de /predict et /report.
    """

    def __init__(
        self,
        app,
        max_requests=DEFAULT_MAX_REQUESTS,
        window_seconds=DEFAULT_WINDOW_SECONDS,
        auth_max_requests=DEFAULT_AUTH_MAX_REQUESTS,
    ):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.auth_max_requests = auth_max_requests
        self.hits = defaultdict(deque)
        self.auth_hits = defaultdict(deque)

    def reset(self):
        """R?initialise les compteurs (utilis? par les tests)."""
        self.hits.clear()
        self.auth_hits.clear()

    async def dispatch(self, request, call_next):
        if request.method == "POST":
            if request.url.path in AUTH_RATE_LIMITED_PATHS:
                bucket = self.auth_hits
                max_requests = self.auth_max_requests
            elif request.url.path in API_RATE_LIMITED_PATHS:
                bucket = self.hits
                max_requests = self.max_requests
            else:
                bucket = None
                max_requests = None
            if bucket is not None:
                client = request.client.host if request.client else "inconnu"
                now = time.monotonic()
                recent = bucket[client]
                while recent and now - recent[0] > self.window_seconds:
                    recent.popleft()
                if len(recent) >= max_requests:
                    retry_after = int(self.window_seconds - (now - recent[0])) + 1
                    return JSONResponse(
                        status_code=429,
                        content={"detail": "Trop de requêtes : réessayez dans quelques instants."},
                        headers={"Retry-After": str(retry_after)},
                    )
                recent.append(now)
        return await call_next(request)
