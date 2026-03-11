#auth_google.py

# =========================
# Imports standards Python
# =========================
import os

# =========================
# Imports tiers (libs externes)
# =========================
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow

# =========================
# Imports local (autres fichiers python)
# =========================
import config


# =========================
# Helpers - OAuth Google (compte utilisateur)
# =========================
def get_oauth_creds(scopes: list[str]) -> Credentials:
    """
    Get OAuth credentials for the user (stored in TOKEN_CACHE_PATH).
    First run opens a browser to authorize.
    """
    
    # S'assurer que les dossiers existent (utile si tu stockes dans .\_cache\...)
    token_dir = os.path.dirname(config.TOKEN_CACHE_PATH)
    if token_dir and not os.path.exists(token_dir):
        os.makedirs(token_dir, exist_ok=True)

    creds = None

    # 1) Charger token existant si présent
    if os.path.exists(config.TOKEN_CACHE_PATH):
        creds = Credentials.from_authorized_user_file(config.TOKEN_CACHE_PATH, scopes=scopes)

    # 2) Rafraîchir si nécessaire
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())

    # 3) Sinon, lancer flow OAuth (ouvre le navigateur)
    if not creds or not creds.valid:
        flow = InstalledAppFlow.from_client_secrets_file(config.OAUTH_CLIENT_SECRET_JSON, scopes=scopes)
        creds = flow.run_local_server(port=0)
        # Sauver le token pour les runs suivants
        with open(config.TOKEN_CACHE_PATH, "w", encoding="utf-8") as f:
            f.write(creds.to_json())

    return creds