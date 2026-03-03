# drive_ops.py


# =========================
# Imports standards Python
# =========================
import os
from pathlib import Path

# =========================
# Imports tiers (libs externes)
# =========================
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseDownload

# =========================
# Imports local (autres fichiers python)
# =========================
import config
from auth_google import get_oauth_creds


# =========================
# Helpers - Google Drive (téléchargement MDB + metadata)
# =========================
def download_mdb_and_get_modified_time() -> str:
    """
    Télécharge le fichier Access (.mdb) depuis Google Drive (Drive partagé)
    en utilisant l’authentification OAuth utilisateur.

    La fonction :
    1) Récupère les métadonnées du fichier (nom, taille, date de modification)
    2) Télécharge le fichier .mdb dans un chemin local temporaire
    3) Retourne la date de dernière modification du fichier dans Google Drive

    Cette date est utilisée comme ExportDate dans Google Sheets afin de
    tracer précisément quelle version du fichier source a été exportée.
    """

    # Scopes OAuth nécessaires :
    # - drive : lire le fichier Access depuis Google Drive et .crire également
    # - spreadsheets  : écrire dans Google Sheets (même token OAuth)
    scopes = [
    "https://www.googleapis.com/auth/drive",         
    "https://www.googleapis.com/auth/spreadsheets",   
    ]
    creds = get_oauth_creds(scopes)             # Récupération (ou création) des credentials OAuth utilisateur

    drive = build("drive", "v3", credentials=creds)     # Création du client Google Drive API

    # 1) Lecture des métadonnées du fichier Access
    # supportsAllDrives=True est obligatoire pour les fichiers situés dans un Drive partagé
    meta = drive.files().get(
    fileId=config.MDB_FILE_ID,
    fields="name,modifiedTime,size",
    supportsAllDrives=True,
    ).execute() 
    modified_time = meta["modifiedTime"]        # Date de dernière modification dans Google Drive

    # 2) Téléchargement du fichier .mdb en local (chemin temporaire)
    Path(os.path.dirname(config.LOCAL_MDB_PATH) or ".").mkdir(parents=True, exist_ok=True)

    request = drive.files().get_media(fileId=config.MDB_FILE_ID, supportsAllDrives=True)
    with open(config.LOCAL_MDB_PATH, "wb") as f:
        downloader = MediaIoBaseDownload(f, request)
        done = False
        while not done:
            status, done = downloader.next_chunk()

     # 3) Retour de la date de modification (utilisée comme ExportDate)
    return modified_time


def publish_sheet_snapshot(export_date: str) -> str:
    """
    Copie la Google Sheet (GSHEET_ID) dans un dossier du Drive partagé en la renommant.
    Retourne l'ID du nouveau fichier.
    """
    scopes = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/spreadsheets",
    ]
    creds = get_oauth_creds(scopes)
    drive = build("drive", "v3", credentials=creds)

    new_name = f"{config.PUBLISH_SNAPSHOT_PREFIX}_{export_date}"

    copied = drive.files().copy(
        fileId=config.GSHEET_ID,
        supportsAllDrives=True,
        body={
            "name": new_name,
            "parents": [config.PUBLISH_DEST_FOLDER_ID],  # la copie est créée directement dans ce dossier
        },
        fields="id,name,parents",
    ).execute()

    print(f"✅ Snapshot publié: {copied['name']} (id={copied['id']})")
    return copied["id"]

def delete_previous_snapshots(keep_file_id: str) -> int:
    """
    Supprime les anciens snapshots Google Sheets dans le dossier du Drive partagé,
    en gardant uniquement le fichier keep_file_id.

    Sécurité :
    - ne supprime que des fichiers Google Sheets
    - uniquement dans PUBLISH_DEST_FOLDER_ID
    - uniquement si le nom commence par PUBLISH_SNAPSHOT_PREFIX + "_"
    """
    scopes = ["https://www.googleapis.com/auth/drive"]
    creds = get_oauth_creds(scopes)
    drive = build("drive", "v3", credentials=creds)

    prefix = f"{config.PUBLISH_SNAPSHOT_PREFIX}_"
    mime = "application/vnd.google-apps.spreadsheet"

    # Lister les fichiers du dossier (Drive partagé inclus)
    q = f"'{config.PUBLISH_DEST_FOLDER_ID}' in parents and trashed = false and mimeType = '{mime}'"

    deleted = 0
    page_token = None

    while True:
        resp = drive.files().list(
            q=q,
            fields="nextPageToken, files(id,name)",
            includeItemsFromAllDrives=True,
            supportsAllDrives=True,
            pageToken=page_token,
        ).execute()

        for f in resp.get("files", []):
            file_id = f["id"]
            name = f.get("name", "")

            # Double sécurité : doit commencer par le préfixe + ne pas être celui qu'on garde
            if file_id != keep_file_id and name.startswith(prefix):
                drive.files().update(
                    fileId=file_id,
                    supportsAllDrives=True,
                    body={"trashed": True},
                ).execute()
                deleted += 1
                print(f"🗑️ Ancien snapshot mis à la corbeille : {name} (id={file_id})")

        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    return deleted


def archive_mdb_with_date(export_date: str) -> None:
    """
    Copie le fichier MDB source dans le Drive partagé
    en le renommant avec la date (ex: Inventaire_20260126.mdb)
    """
    scopes = ["https://www.googleapis.com/auth/drive"]
    creds = get_oauth_creds(scopes)
    drive = build("drive", "v3", credentials=creds)

    new_name = f"{config.MDB_ARCHIVE_PREFIX}_{export_date}.mdb"

    copied = drive.files().copy(
        fileId=config.MDB_FILE_ID,
        supportsAllDrives=True,
        body={
            "name": new_name,
            "parents": [config.ARCHIVE_MDB_FOLDER_ID],
        },
        fields="id,name",
    ).execute()

    print(f"✅ MDB archivé : {copied['name']}")
    return copied["id"]

# test et debug
def debug_list_snapshots() -> None:
    """Affiche les Google Sheets du dossier cible + indique lesquels matchent le préfixe."""
    scopes = ["https://www.googleapis.com/auth/drive"]
    creds = get_oauth_creds(scopes)
    drive = build("drive", "v3", credentials=creds)

    prefix = f"{config.PUBLISH_SNAPSHOT_PREFIX}_"
    mime = "application/vnd.google-apps.spreadsheet"

    q = f"'{config.PUBLISH_DEST_FOLDER_ID}' in parents and trashed = false and mimeType = '{mime}'"

    page_token = None
    print(f"DEBUG dossier={config.PUBLISH_DEST_FOLDER_ID} prefix='{prefix}'")
    while True:
        resp = drive.files().list(
            q=q,
            fields="nextPageToken, files(id,name)",
            includeItemsFromAllDrives=True,
            supportsAllDrives=True,
            pageToken=page_token,
        ).execute()

        files = resp.get("files", [])
        if not files and page_token is None:
            print("DEBUG: aucun fichier retourné par l'API dans ce dossier.")
        for f in files:
            name = f.get("name", "")
            tag = "MATCH" if name.startswith(prefix) else "skip"
            print(f" - {tag}: {name} (id={f['id']})")

        page_token = resp.get("nextPageToken")
        if not page_token:
            break

def debug_get_file(file_id: str) -> None:
    """Affiche les métadonnées d'un fichier Drive pour valider l'ID et les accès."""
    scopes = ["https://www.googleapis.com/auth/drive"]
    creds = get_oauth_creds(scopes)
    drive = build("drive", "v3", credentials=creds)

    try:
        meta = drive.files().get(
            fileId=file_id,
            supportsAllDrives=True,
            fields="id,name,mimeType,parents,driveId,trashed,owners(emailAddress),capabilities(canDelete,canTrash,canEdit)"
,
        ).execute()
        print("✅ Fichier trouvé :")
        print(meta)
    except HttpError as e:
        print(f"❌ GET échoué (status={e.resp.status}) : {e}")


def debug_delete_one(file_id: str) -> None:
    """Supprime un fichier Drive par ID (test)."""
    scopes = ["https://www.googleapis.com/auth/drive"]
    creds = get_oauth_creds(scopes)
    drive = build("drive", "v3", credentials=creds)

    try:
        drive.files().update(
            fileId=file_id,
            supportsAllDrives=True,
            body={"trashed": True},
        ).execute()
        print(f"✅ Fichier déplacé à la corbeille (id={file_id})")
    except HttpError as e:
        print(f"❌ Suppression échouée (status={e.resp.status}) : {e}")