"""Configuration commune des tests de l'API."""

import os

# La limite de requêtes (US12) est lue à l'import de security.py. On la relève pour les tests,
# afin que l'application réelle ne renvoie pas d'erreur 429 pendant la suite de tests.
# Les tests de l'US12 fixent leur propre limite et ne sont pas concernés.
os.environ.setdefault("RATE_LIMIT_MAX", "1000")