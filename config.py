# config.py
# =========================
# Configuration (projet)
# =========================

# --- Google Drive (source du fichier Access) ---
MDB_FILE_ID = "1QKFIT6kJuouVcYTBIT-cNOrCnuqylwGd"
LOCAL_MDB_PATH = r".\_cache\source.mdb"     # Chemin local temporaire pour télécharger le .mdb

# --- OAuth (compte utilisateur Google) ---
# Fichier client OAuth (Desktop app)
OAUTH_CLIENT_SECRET_JSON = r"C:\Users\FrinziH\Downloads\drive\Epicerie_Detour\access_to_sheets\_cache\client_secret.json"
TOKEN_CACHE_PATH = r".\_cache\token.json"      # Token OAuth généré automatiquement au premier login

# --- Google Sheets (destination) ---
GSHEET_ID = "1wm4vI3YdJv_31aHaqi3EWi3CB82hVavOLbrFQvKpx3c"
GWORKSHEET_NAME = "Articles"

# --- Access / ODBC ---
# Nom du DSN ODBC configuré sur Windows (Access 32 bits)
DSN_NAME = "MS Access Database"
TABLE_NAME = "Articles"

# --- Export ---
EXPORT_FULL = True  # True = toutes les lignes / False = échantillon
SAMPLE_ROWS = 5     # utilisé si EXPORT_FULL = False
EXPORT_DATE_FORMAT = "%Y-%m-%d"

# --- Sélection des colonnes Access (ordre final dans Google Sheets) ---
# NB : ExportDate est ajoutée côté Python (n'existe pas dans Access)
COLUMNS = [
    "ExportDate",
    "ID",
    "NoArticle",
    "Description",
    "Departement",
    "QtePoids",
    "QteMesure",
    "QteUnite",
    "QteVendu",
    "DateCree",
    "DateVendu",
    "DateModifie",
]

# =========================
# Publication (snapshot) vers Drive partagé
# =========================

# ID du dossier destination dans le Drive partagé (URL .../folders/<ID>)
PUBLISH_DEST_FOLDER_ID = "1Fne5b-xlasXgJ6lCfyc_EIUhG2UpOLX9"

# Préfixe pour le nom du fichier copié (snapshot)
# Exemple final attendu : ArticlesVendus_20260126
PUBLISH_SNAPSHOT_PREFIX = "ArticlesVendus"

# =========================
# Archivage MDB (optionnel)
# =========================

# Mettre True si tu veux aussi copier le .mdb source dans le Drive partagé
ARCHIVE_MDB_ENABLED = True

# ID du dossier destination pour les archives .mdb (peut être le même ou un autre)
ARCHIVE_MDB_FOLDER_ID = "1PorJJdEuq9h2J9IQdEbh42NTywNOwNNi"
MDB_ARCHIVE_PREFIX = "Inventaire"
