"""US12 : en-têtes de sécurité HTTP et limitation des requêtes.

Deux middlewares, branchés dans main.py (voir les deux lignes à ajouter en bas de ce fichier).

Limites connues (acceptables pour un prototype) :
- le compteur est en mémoire et propre à un processus ;
- la limite est appliquée par adresse IP du client. L'interface Streamlit appelle l'API
  depuis son propre serveur : tous les utilisateurs partagent donc la même adresse et le
  même compteur. Une limite par utilisateur sera possible avec l'authentification (US11).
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
RATE_LIMITED_PATHS = {"/predict", "/report"}
DEFAULT_MAX_REQUESTS = int(os.getenv("RATE_LIMIT_MAX", "20"))
DEFAULT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW", "60"))


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Limite le nombre de POST sur /predict et /report par client et par fenêtre de temps.

    Au-delà de la limite : erreur 429 avec l'en-tête Retry-After (secondes à attendre).
    Les deux endpoints partagent le même compteur, car /report relance une analyse.
    """

    def __init__(self, app, max_requests=DEFAULT_MAX_REQUESTS, window_seconds=DEFAULT_WINDOW_SECONDS):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.hits = defaultdict(deque)

    async def dispatch(self, request, call_next):
        if request.method == "POST" and request.url.path in RATE_LIMITED_PATHS:
            client = request.client.host if request.client else "inconnu"
            now = time.monotonic()
            recent = self.hits[client]
            while recent and now - recent[0] > self.window_seconds:
                recent.popleft()
            if len(recent) >= self.max_requests:
                retry_after = int(self.window_seconds - (now - recent[0])) + 1
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Trop de requêtes : réessayez dans quelques instants."},
                    headers={"Retry-After": str(retry_after)},
                )
            recent.append(now)
        return await call_next(request)


# ---------------------------------------------------------------------------
# À ajouter dans main.py (après les include_router) :
#
#   from security import RateLimitMiddleware, SecurityHeadersMiddleware
#   app.add_middleware(RateLimitMiddleware)
#   app.add_middleware(SecurityHeadersMiddleware)  # en dernier = couche la plus externe,
#                                                  # pour que même les réponses 429 aient les en-têtes
# ---------------------------------------------------------------------------
